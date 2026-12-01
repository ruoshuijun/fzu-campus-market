"""成员三：预订领域服务（reserve / cancel / confirm / expire_due）。

契约见 docs/公共约定.md 第 4 节：函数签名与关键字参数不变；前三个返回
`core.results.Result`，`expire_due` 返回实际释放数量。

统一约定：
- 所有状态写入都在 ``transaction.atomic()`` 内，先 ``lock_listing()`` 锁 Listing，
  再 ``select_for_update()`` 锁 Reservation；到期归一化只用 ``release_if_expired()``。
- 权限先判，再做到期归一化；未授权请求不改数据库。
- 业务冲突正常返回 Result（401/403/404/409/422），让锁内已完成的到期释放一起提交；
  只有真正的数据库异常才让事务回滚。
"""
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.locking import lock_listing, release_if_expired
from core.models import Listing, Reservation
from core.results import Result

ACTIVE = Reservation.Status.ACTIVE
CANCELLED = Reservation.Status.CANCELLED
EXPIRED = Reservation.Status.EXPIRED
COMPLETED = Reservation.Status.COMPLETED
VOID = Reservation.Status.VOID

TERMINAL = {CANCELLED, EXPIRED, COMPLETED, VOID}


def _as_uuid(value):
    """把视图传来的字符串或 UUID 统一成 UUID；非法值返回 None。"""
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def _actor_problem(actor):
    if actor is None or not getattr(actor, "is_authenticated", False):
        return Result(status=401, code="AUTH_REQUIRED", message="请先登录")
    if not getattr(actor, "is_active", False):
        return Result(status=403, code="FORBIDDEN", message="账号已停用")
    return None


def _payload(listing, reservation):
    """成功返回的公共数据：UUID 与时间一律转字符串。"""
    return {
        "reservation_id": str(reservation.pk),
        "listing_id": listing.pk,
        "status": reservation.status,
        "listing_status": listing.status,
        "expires_at": reservation.expires_at.isoformat(),
        "buyer_confirmed": reservation.buyer_confirmed_at is not None,
        "seller_confirmed": reservation.seller_confirmed_at is not None,
    }


def _replay_result(listing, replay):
    """同一买家同一 request_key 的重试：返回原记录，不新建、不复活终态。"""
    if replay.listing_id != listing.pk:
        return Result(status=409, code="STATE_CONFLICT", message="该 request_key 已用于其他物品")
    return Result(data=_payload(listing, replay))


def _locked_reservation(state, reservation_id):
    """复用锁定的当前占用，让到期回收和调用方更新同一个对象。"""
    if state.active is not None and state.active.pk == reservation_id:
        return state.active
    return Reservation.objects.select_for_update().get(listing=state.listing, pk=reservation_id)


def reserve(*, buyer, listing_id, request_key):
    """买家预订一件 AVAILABLE 物品，返回 201；同一 key 重放返回 200。"""
    denied = _actor_problem(buyer)
    if denied:
        return denied
    key = _as_uuid(request_key)
    if key is None:
        return Result(status=422, code="VALIDATION_ERROR", message="request_key 必须为 UUID")
    try:
        listing_key = int(listing_id)
    except (TypeError, ValueError):
        return Result(status=404, code="NOT_FOUND", message="物品不存在")

    with transaction.atomic():
        try:
            state = lock_listing(listing_key)
        except Listing.DoesNotExist:
            return Result(status=404, code="NOT_FOUND", message="物品不存在")
        listing = state.listing
        if listing.seller_id == buyer.pk:
            return Result(status=403, code="FORBIDDEN", message="不能预订自己发布的物品")
        replay = Reservation.objects.filter(buyer=buyer, request_key=key).first()
        if replay is not None:
            # 重放只处理原预订的到期，保留后来创建的占用。
            if state.active is not None and state.active.pk == replay.pk:
                replay = state.active
                release_if_expired(state)
            return _replay_result(listing, replay)

        now = timezone.now()
        release_if_expired(state, now=now)
        if state.listing.status != Listing.Status.AVAILABLE:
            return Result(
                status=409,
                code="STATE_CONFLICT",
                message=f"物品当前状态为「{state.listing.get_status_display()}」，不能预订",
            )
        expires_at = now + timedelta(seconds=settings.RESERVATION_TTL_SECONDS)
        try:
            # 保存点内的唯一约束失败只回滚这一段，外层事务仍可继续处理。
            with transaction.atomic():
                reservation = Reservation.objects.create(
                    listing=state.listing,
                    buyer=buyer,
                    request_key=key,
                    expires_at=expires_at,
                )
        except IntegrityError:
            replay = Reservation.objects.filter(buyer=buyer, request_key=key).first()
            if replay is not None:
                return _replay_result(state.listing, replay)
            return Result(status=409, code="STATE_CONFLICT", message="物品刚刚被其他买家预订")
        state.listing.status = Listing.Status.RESERVED
        state.listing.save(update_fields=["status", "updated_at"])
        return Result(status=201, data=_payload(state.listing, reservation))


def cancel(*, actor, reservation_id):
    """买家在有效期内取消自己的预订；重复取消返回当前结果，无新增副作用。"""
    denied = _actor_problem(actor)
    if denied:
        return denied
    reservation_key = _as_uuid(reservation_id)
    if reservation_key is None:
        return Result(status=404, code="NOT_FOUND", message="预订不存在")
    try:
        pre = Reservation.objects.only("listing_id", "buyer_id").get(pk=reservation_key)
    except Reservation.DoesNotExist:
        return Result(status=404, code="NOT_FOUND", message="预订不存在")
    if pre.buyer_id != actor.pk:
        return Result(status=403, code="FORBIDDEN", message="只有买家可以取消自己的预订")

    with transaction.atomic():
        try:
            state = lock_listing(pre.listing_id)
        except Listing.DoesNotExist:
            return Result(status=404, code="NOT_FOUND", message="物品不存在")
        try:
            reservation = _locked_reservation(state, reservation_key)
        except Reservation.DoesNotExist:
            return Result(status=404, code="NOT_FOUND", message="预订不存在")
        if reservation.buyer_id != actor.pk:  # 锁内复核
            return Result(status=403, code="FORBIDDEN", message="只有买家可以取消自己的预订")
        listing = state.listing
        if reservation is state.active:
            release_if_expired(state)
        if reservation.status == ACTIVE:
            reservation.status = CANCELLED
            reservation.save(update_fields=["status", "updated_at"])
            if listing.status == Listing.Status.RESERVED:
                listing.status = Listing.Status.AVAILABLE
                listing.save(update_fields=["status", "updated_at"])
            return Result(data=_payload(listing, reservation))
        if reservation.status == CANCELLED:
            return Result(data=_payload(listing, reservation))
        return Result(
            status=409,
            code="STATE_CONFLICT",
            message=f"预订已{reservation.get_status_display()}，不能取消",
        )


def confirm(*, actor, reservation_id):
    """买卖双方各确认一次；第二方确认后预订与物品都变为 COMPLETED。"""
    denied = _actor_problem(actor)
    if denied:
        return denied
    reservation_key = _as_uuid(reservation_id)
    if reservation_key is None:
        return Result(status=404, code="NOT_FOUND", message="预订不存在")
    try:
        pre = (
            Reservation.objects.select_related("listing")
            .only("listing__seller_id", "buyer_id")
            .get(pk=reservation_key)
        )
    except Reservation.DoesNotExist:
        return Result(status=404, code="NOT_FOUND", message="预订不存在")
    if actor.pk not in (pre.buyer_id, pre.listing.seller_id):
        return Result(status=403, code="FORBIDDEN", message="只有交易双方可以确认")

    with transaction.atomic():
        try:
            state = lock_listing(pre.listing_id)
        except Listing.DoesNotExist:
            return Result(status=404, code="NOT_FOUND", message="物品不存在")
        listing = state.listing
        try:
            reservation = _locked_reservation(state, reservation_key)
        except Reservation.DoesNotExist:
            return Result(status=404, code="NOT_FOUND", message="预订不存在")
        if actor.pk not in (reservation.buyer_id, listing.seller_id):  # 锁内复核
            return Result(status=403, code="FORBIDDEN", message="只有交易双方可以确认")
        now = timezone.now()
        if reservation is state.active:
            release_if_expired(state, now=now)
        if reservation.status == COMPLETED:
            return Result(data=_payload(listing, reservation))  # 完成后重试返回原结果
        if reservation.status != ACTIVE:
            return Result(
                status=409,
                code="STATE_CONFLICT",
                message=f"预订已{reservation.get_status_display()}，不能确认",
            )

        is_buyer = actor.pk == reservation.buyer_id
        if (is_buyer and reservation.buyer_confirmed_at) or (
            not is_buyer and reservation.seller_confirmed_at
        ):
            # 同一侧重复确认：不算双确认，也不延长或缩短期限。
            return Result(data=_payload(listing, reservation))

        if is_buyer:
            reservation.buyer_confirmed_at = now
        else:
            reservation.seller_confirmed_at = now
        update_fields = ["updated_at", "buyer_confirmed_at" if is_buyer else "seller_confirmed_at"]
        if reservation.buyer_confirmed_at and reservation.seller_confirmed_at:
            reservation.status = COMPLETED
            update_fields.append("status")
            listing.status = Listing.Status.COMPLETED
            listing.save(update_fields=["status", "updated_at"])
        reservation.save(update_fields=update_fields)
        return Result(data=_payload(listing, reservation))


def expire_due(*, now=None):
    """回收全部到期预订，返回释放数量；按物品逐个短事务，可重复执行。"""
    now = now or timezone.now()
    listing_ids = list(
        Reservation.objects.filter(status=ACTIVE, expires_at__lte=now)
        .order_by("listing_id")
        .values_list("listing_id", flat=True)
        .distinct()
    )
    released = 0
    for listing_id in listing_ids:
        try:
            with transaction.atomic():
                if release_if_expired(lock_listing(listing_id), now=now):
                    released += 1
        except Listing.DoesNotExist:
            continue
    return released
