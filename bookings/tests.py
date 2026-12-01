"""成员三：预订、取消、到期回收与双方确认的测试。

运行：``.venv\\Scripts\\python.exe manage.py test bookings``
SQLite 覆盖功能与状态机；真实抢单并发只在 PostgreSQL 下启用（见文件末尾）。
"""
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest import mock, skipUnless

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import Listing, Reservation
from moderation.services import hide_listing

from . import services


class BookingFixtureMixin:
    def setUp(self):
        User = get_user_model()
        self.seller = User.objects.create_user(username="seller1", password="ExamplePass123!", first_name="卖家甲")
        self.buyer = User.objects.create_user(username="buyer1", password="ExamplePass123!", first_name="买家乙")
        self.other = User.objects.create_user(username="buyer2", password="ExamplePass123!", first_name="买家丙")
        self.admin = User.objects.create_user(username="staff1", password="ExamplePass123!", is_staff=True)
        self.item = Listing.objects.create(
            seller=self.seller, title="台灯", description="九成新", price="30.00", meeting_place="图书馆门口"
        )

    def make_reservation(self, **overrides):
        self.item.status = Listing.Status.RESERVED
        self.item.save(update_fields=["status"])
        fields = {
            "listing": self.item,
            "buyer": self.buyer,
            "request_key": uuid.uuid4(),
            "expires_at": timezone.now() + timedelta(hours=2),
        }
        fields.update(overrides)
        return Reservation.objects.create(**fields)

    def force_expired(self, reservation, *, seconds_ago=1):
        """把预订改成已到期；同时回拨 created_at 以满足 expires_at > created_at 约束。"""
        Reservation.objects.filter(pk=reservation.pk).update(
            expires_at=timezone.now() - timedelta(seconds=seconds_ago),
            created_at=timezone.now() - timedelta(hours=3),
        )
        reservation.refresh_from_db()
        return reservation

    def call_when_lock_crosses_expiry(self, operation, reservation, **kwargs):
        lock_listing = services.lock_listing
        expires_at = reservation.expires_at
        with mock.patch.object(timezone, "now", return_value=expires_at - timedelta(microseconds=1)) as clock:
            def acquire_lock(listing_id):
                state = lock_listing(listing_id)
                clock.return_value = expires_at
                return state

            with mock.patch.object(services, "lock_listing", side_effect=acquire_lock):
                return operation(**kwargs)


class ReserveServiceTests(BookingFixtureMixin, TestCase):
    def test_available_listing_is_reserved_with_201(self):
        result = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4())
        self.assertEqual(result.status, 201)
        self.assertEqual(result.data["status"], Reservation.Status.ACTIVE)
        self.assertEqual(result.data["listing_status"], Listing.Status.RESERVED)
        self.assertIsInstance(result.data["reservation_id"], str)
        self.assertIsInstance(result.data["expires_at"], str)
        self.assertEqual(Reservation.objects.filter(status="ACTIVE").count(), 1)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.RESERVED)

    @override_settings(RESERVATION_TTL_SECONDS=3600)
    def test_expiry_uses_configured_ttl(self):
        before = timezone.now()
        result = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4())
        reservation = Reservation.objects.get(pk=result.data["reservation_id"])
        self.assertGreaterEqual(reservation.expires_at, before + timedelta(seconds=3600))
        self.assertLess(reservation.expires_at, timezone.now() + timedelta(seconds=3601))

    def test_cannot_reserve_own_listing(self):
        result = services.reserve(buyer=self.seller, listing_id=self.item.pk, request_key=uuid.uuid4())
        self.assertEqual(result.status, 403)
        self.assertEqual(result.code, "FORBIDDEN")
        self.assertFalse(Reservation.objects.exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_non_available_status_is_rejected(self):
        for status in [Listing.Status.OFF_SHELF, Listing.Status.COMPLETED, Listing.Status.HIDDEN]:
            self.item.status = status
            self.item.save(update_fields=["status"])
            result = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4())
            self.assertEqual(result.status, 409, status)
            self.assertEqual(result.code, "STATE_CONFLICT")
        self.assertFalse(Reservation.objects.exists())

    def test_reserved_listing_is_rejected_for_second_buyer(self):
        services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4())
        result = services.reserve(buyer=self.other, listing_id=self.item.pk, request_key=uuid.uuid4())
        self.assertEqual(result.status, 409)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_expired_hold_is_released_before_new_reservation(self):
        expired = self.force_expired(self.make_reservation())
        result = services.reserve(buyer=self.other, listing_id=self.item.pk, request_key=uuid.uuid4())
        self.assertEqual(result.status, 201)
        expired.refresh_from_db()
        self.assertEqual(expired.status, Reservation.Status.EXPIRED)
        self.assertEqual(Reservation.objects.filter(status="ACTIVE").count(), 1)

    def test_reserve_releases_hold_that_expires_while_waiting_for_lock(self):
        original = self.make_reservation()
        result = self.call_when_lock_crosses_expiry(
            services.reserve, original, buyer=self.other, listing_id=self.item.pk, request_key=uuid.uuid4()
        )
        self.assertEqual(result.status, 201)
        original.refresh_from_db()
        self.assertEqual(original.status, Reservation.Status.EXPIRED)

    def test_replay_same_key_returns_original_with_200(self):
        key = uuid.uuid4()
        first = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=key)
        again = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=key)
        self.assertEqual(first.status, 201)
        self.assertEqual(again.status, 200)
        self.assertEqual(first.data["reservation_id"], again.data["reservation_id"])
        self.assertEqual(Reservation.objects.count(), 1)

    def test_replay_key_on_other_listing_is_conflict(self):
        key = uuid.uuid4()
        second_item = Listing.objects.create(
            seller=self.seller, title="鼠标", description="正常", price="20.00", meeting_place="食堂"
        )
        services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=key)
        result = services.reserve(buyer=self.buyer, listing_id=second_item.pk, request_key=key)
        self.assertEqual(result.status, 409)
        self.assertEqual(result.code, "STATE_CONFLICT")
        self.assertEqual(Reservation.objects.count(), 1)
        second_item.refresh_from_db()
        self.assertEqual(second_item.status, Listing.Status.AVAILABLE)

    def test_terminal_record_is_not_revived_by_replay(self):
        key = uuid.uuid4()
        services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=key)
        reservation = Reservation.objects.get()
        self.force_expired(reservation)
        result = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=key)
        self.assertEqual(result.status, 200)
        self.assertEqual(result.data["status"], Reservation.Status.EXPIRED)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertFalse(Reservation.objects.filter(status="ACTIVE").exists())

    def test_invalid_key_and_missing_listing(self):
        self.assertEqual(
            services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key="not-a-uuid").status, 422
        )
        self.assertEqual(
            services.reserve(buyer=self.buyer, listing_id=999999, request_key=uuid.uuid4()).status, 404
        )

    def test_anonymous_and_inactive_are_denied(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertEqual(
            services.reserve(buyer=AnonymousUser(), listing_id=self.item.pk, request_key=uuid.uuid4()).status, 401
        )
        self.buyer.is_active = False
        self.assertEqual(
            services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4()).status, 403
        )
        self.assertFalse(Reservation.objects.exists())

    def test_database_conflict_returns_409_without_partial_write(self):
        with mock.patch(
            "bookings.services.Reservation.objects.create", side_effect=IntegrityError("模拟并发唯一约束冲突")
        ):
            result = services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4())
        self.assertEqual(result.status, 409)
        self.assertEqual(result.code, "STATE_CONFLICT")
        self.assertFalse(Reservation.objects.exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)
        # 保存点已回滚，后续请求仍可正常使用外层事务
        self.assertEqual(
            services.reserve(buyer=self.buyer, listing_id=self.item.pk, request_key=uuid.uuid4()).status, 201
        )


class CancelServiceTests(BookingFixtureMixin, TestCase):
    def test_buyer_cancel_restores_listing(self):
        reservation = self.make_reservation()
        result = services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(result.status, 200)
        self.assertEqual(result.data["status"], Reservation.Status.CANCELLED)
        self.assertEqual(result.data["listing_status"], Listing.Status.AVAILABLE)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_repeat_cancel_is_idempotent(self):
        reservation = self.make_reservation()
        services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        again = services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(again.status, 200)
        self.assertEqual(again.data["status"], Reservation.Status.CANCELLED)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_repeat_cancel_preserves_another_buyers_newer_hold(self):
        original = self.make_reservation()
        services.cancel(actor=self.buyer, reservation_id=original.pk)
        newer = self.force_expired(self.make_reservation(buyer=self.other))

        result = services.cancel(actor=self.buyer, reservation_id=original.pk)

        self.assertEqual(result.status, 200)
        self.assertEqual(result.data["status"], Reservation.Status.CANCELLED)
        newer.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(newer.status, Reservation.Status.ACTIVE)
        self.assertEqual(self.item.status, Listing.Status.RESERVED)

    def test_other_student_cannot_cancel_and_changes_nothing(self):
        reservation = self.make_reservation()
        self.force_expired(reservation)
        for actor in (self.other, self.seller):
            result = services.cancel(actor=actor, reservation_id=reservation.pk)
            self.assertEqual(result.status, 403)
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.ACTIVE)
        self.assertEqual(self.item.status, Listing.Status.RESERVED)

    def test_buyer_can_cancel_after_one_side_confirmed(self):
        reservation = self.make_reservation()
        services.confirm(actor=self.seller, reservation_id=reservation.pk)
        result = services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(result.status, 200)
        self.assertEqual(result.data["status"], Reservation.Status.CANCELLED)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_cancel_after_expiry_releases_then_conflicts(self):
        reservation = self.force_expired(self.make_reservation())
        result = services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(result.status, 409)
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_cancel_at_expiry_after_waiting_for_lock_releases_then_conflicts(self):
        reservation = self.make_reservation()
        result = self.call_when_lock_crosses_expiry(
            services.cancel, reservation, actor=self.buyer, reservation_id=reservation.pk
        )
        self.assertEqual(result.status, 409)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)

    def test_completed_and_void_cannot_be_cancelled(self):
        reservation = self.make_reservation()
        reservation.status = Reservation.Status.COMPLETED
        reservation.buyer_confirmed_at = timezone.now()
        reservation.seller_confirmed_at = timezone.now()
        reservation.save()
        self.assertEqual(services.cancel(actor=self.buyer, reservation_id=reservation.pk).status, 409)

        other_item = Listing.objects.create(
            seller=self.seller, title="鼠标", description="正常", price="20.00", meeting_place="食堂",
            status=Listing.Status.RESERVED,
        )
        voided = Reservation.objects.create(
            listing=other_item, buyer=self.buyer, request_key=uuid.uuid4(),
            status=Reservation.Status.VOID, expires_at=timezone.now() + timedelta(hours=1),
        )
        self.assertEqual(services.cancel(actor=self.buyer, reservation_id=voided.pk).status, 409)
        voided.refresh_from_db()
        self.assertEqual(voided.status, Reservation.Status.VOID)

    def test_anonymous_and_missing_reservation(self):
        reservation = self.make_reservation()
        from django.contrib.auth.models import AnonymousUser

        self.assertEqual(services.cancel(actor=AnonymousUser(), reservation_id=reservation.pk).status, 401)
        self.assertEqual(services.cancel(actor=self.buyer, reservation_id=uuid.uuid4()).status, 404)


class ConfirmServiceTests(BookingFixtureMixin, TestCase):
    def test_buyer_then_seller_completes_both_records(self):
        reservation = self.make_reservation()
        first = services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(first.status, 200)
        self.assertEqual(first.data["status"], Reservation.Status.ACTIVE)
        self.assertTrue(first.data["buyer_confirmed"])
        self.assertFalse(first.data["seller_confirmed"])

        second = services.confirm(actor=self.seller, reservation_id=reservation.pk)
        self.assertEqual(second.status, 200)
        self.assertEqual(second.data["status"], Reservation.Status.COMPLETED)
        reservation.refresh_from_db()
        self.assertIsNotNone(reservation.buyer_confirmed_at)
        self.assertIsNotNone(reservation.seller_confirmed_at)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.COMPLETED)

    def test_seller_first_then_buyer_completes(self):
        reservation = self.make_reservation()
        services.confirm(actor=self.seller, reservation_id=reservation.pk)
        result = services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(result.data["status"], Reservation.Status.COMPLETED)

    def test_same_side_repeat_does_not_complete_or_shift_expiry(self):
        reservation = self.make_reservation()
        original_expiry = reservation.expires_at
        services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        again = services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(again.status, 200)
        self.assertEqual(again.data["status"], Reservation.Status.ACTIVE)
        reservation.refresh_from_db()
        self.assertIsNone(reservation.seller_confirmed_at)
        self.assertEqual(reservation.expires_at, original_expiry)

        services.confirm(actor=self.seller, reservation_id=reservation.pk)
        seller_again = services.confirm(actor=self.seller, reservation_id=reservation.pk)
        self.assertEqual(seller_again.data["status"], Reservation.Status.COMPLETED)

    def test_retry_after_completion_returns_original_result(self):
        reservation = self.make_reservation()
        services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        first = services.confirm(actor=self.seller, reservation_id=reservation.pk)
        retry = services.confirm(actor=self.seller, reservation_id=reservation.pk)
        self.assertEqual(first.status, 200)
        self.assertEqual(retry.status, 200)
        self.assertEqual(retry.data["status"], Reservation.Status.COMPLETED)
        self.assertEqual(first.data["reservation_id"], retry.data["reservation_id"])
        self.assertEqual(Reservation.objects.count(), 1)

    def test_non_participant_is_forbidden_and_changes_nothing(self):
        reservation = self.make_reservation()
        for actor in (self.other, self.admin):
            result = services.confirm(actor=actor, reservation_id=reservation.pk)
            self.assertEqual(result.status, 403)
        reservation.refresh_from_db()
        self.assertIsNone(reservation.buyer_confirmed_at)
        self.assertIsNone(reservation.seller_confirmed_at)
        self.assertEqual(reservation.status, Reservation.Status.ACTIVE)

    def test_expired_confirmation_releases_then_conflicts(self):
        reservation = self.force_expired(self.make_reservation())
        result = services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(result.status, 409)
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertIsNone(reservation.buyer_confirmed_at)
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_second_confirmation_at_expiry_after_waiting_for_lock_conflicts(self):
        reservation = self.make_reservation(buyer_confirmed_at=timezone.now())
        result = self.call_when_lock_crosses_expiry(
            services.confirm, reservation, actor=self.seller, reservation_id=reservation.pk
        )
        self.assertEqual(result.status, 409)
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertIsNone(reservation.seller_confirmed_at)
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_cancelled_and_void_cannot_be_confirmed(self):
        reservation = self.make_reservation()
        services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(services.confirm(actor=self.seller, reservation_id=reservation.pk).status, 409)

        other_item = Listing.objects.create(
            seller=self.seller, title="鼠标", description="正常", price="20.00", meeting_place="食堂",
            status=Listing.Status.RESERVED,
        )
        voided = Reservation.objects.create(
            listing=other_item, buyer=self.buyer, request_key=uuid.uuid4(),
            status=Reservation.Status.VOID, expires_at=timezone.now() + timedelta(hours=1),
        )
        self.assertEqual(services.confirm(actor=self.seller, reservation_id=voided.pk).status, 409)

    def test_admin_hide_voids_and_blocks_confirmation(self):
        reservation = self.make_reservation()
        hide_listing(actor=self.admin, listing_id=self.item.pk, reason="违规")
        result = services.confirm(actor=self.buyer, reservation_id=reservation.pk)
        self.assertEqual(result.status, 409)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.VOID)

    def test_missing_reservation_returns_404(self):
        self.assertEqual(services.confirm(actor=self.buyer, reservation_id=uuid.uuid4()).status, 404)


class ExpireTests(BookingFixtureMixin, TestCase):
    def test_expire_due_releases_only_due_reservations(self):
        due = self.force_expired(self.make_reservation())
        later = self.make_reservation(
            listing=Listing.objects.create(
                seller=self.seller, title="鼠标", description="正常", price="20.00", meeting_place="食堂"
            ),
            buyer=self.other,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        count = services.expire_due()
        self.assertEqual(count, 1)
        due.refresh_from_db()
        later.refresh_from_db()
        self.assertEqual(due.status, Reservation.Status.EXPIRED)
        self.assertEqual(later.status, Reservation.Status.ACTIVE)

    def test_exact_expiry_boundary_releases(self):
        reservation = self.make_reservation()
        self.assertEqual(services.expire_due(now=reservation.expires_at - timedelta(microseconds=1)), 0)
        self.assertEqual(services.expire_due(now=reservation.expires_at), 1)

    def test_expire_due_is_repeatable(self):
        self.force_expired(self.make_reservation())
        self.assertEqual(services.expire_due(), 1)
        self.assertEqual(services.expire_due(), 0)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_delayed_task_still_releases_expired_hold(self):
        """任务晚跑（worker 停了很久/机器休眠）也要把早已到期的占用补放。"""
        reservation = self.make_reservation()
        Reservation.objects.filter(pk=reservation.pk).update(
            expires_at=timezone.now() - timedelta(hours=5),
            created_at=timezone.now() - timedelta(hours=8),
        )
        self.assertEqual(services.expire_due(now=timezone.now() + timedelta(hours=1)), 1)
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_expire_command_reports_count(self):
        self.force_expired(self.make_reservation())
        out = StringIO()
        call_command("expire_reservations", stdout=out)
        self.assertIn("已释放 1 条到期预订", out.getvalue())
        empty = StringIO()
        call_command("expire_reservations", stdout=empty)
        self.assertIn("没有到期", empty.getvalue())

    def test_worker_once_mode(self):
        self.force_expired(self.make_reservation())
        out = StringIO()
        call_command("run_expiry_worker", "--once", "--interval", "5", stdout=out)
        self.assertIn("已释放 1 条到期预订", out.getvalue())

    def test_worker_rejects_bad_interval(self):
        with self.assertRaises(CommandError):
            call_command("run_expiry_worker", "--interval", "0")

    def test_worker_loops_until_interrupt(self):
        with mock.patch(
            "bookings.management.commands.run_expiry_worker.expire_due", return_value=2
        ) as fake, mock.patch(
            "bookings.management.commands.run_expiry_worker.time.sleep", side_effect=KeyboardInterrupt
        ):
            out = StringIO()
            call_command("run_expiry_worker", "--interval", "1", stdout=out)
        self.assertEqual(fake.call_count, 1)
        self.assertIn("已释放 2 条到期预订", out.getvalue())
        self.assertIn("已停止到期回收 worker", out.getvalue())

    def test_worker_survives_one_bad_round(self):
        calls = {"n": 0}
        sleeps = {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("模拟数据库抖动")
            return 0

        def fake_sleep(_seconds):
            sleeps["n"] += 1
            if sleeps["n"] >= 2:
                raise KeyboardInterrupt

        with mock.patch(
            "bookings.management.commands.run_expiry_worker.expire_due", side_effect=flaky
        ), mock.patch(
            "bookings.management.commands.run_expiry_worker.time.sleep", side_effect=fake_sleep
        ):
            out, err = StringIO(), StringIO()
            call_command("run_expiry_worker", "--interval", "1", stdout=out, stderr=err)
        self.assertEqual(calls["n"], 2)
        self.assertIn("本轮回收失败", err.getvalue())
        self.assertIn("已释放 0 条到期预订", out.getvalue())
        self.assertIn("已停止到期回收 worker", out.getvalue())


class BookingHttpTests(BookingFixtureMixin, TestCase):
    def reserve(self, *, buyer=None, key=None):
        if buyer:
            self.client.force_login(buyer)
        return self.client.post(
            reverse("bookings:reserve", args=[self.item.pk]), {"request_key": str(key or uuid.uuid4())}
        )

    def test_reserve_endpoint_returns_201_json(self):
        response = self.reserve(buyer=self.buyer)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["data"]["status"], "ACTIVE")
        self.assertEqual(body["data"]["listing_id"], self.item.pk)
        self.assertIsInstance(body["data"]["expires_at"], str)

    def test_reserve_endpoint_rejects_bad_key_with_422(self):
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("bookings:reserve", args=[self.item.pk]), {"request_key": "abc"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_ERROR")

    def test_reserve_endpoint_404_for_missing_listing(self):
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("bookings:reserve", args=[999999]), {"request_key": str(uuid.uuid4())})
        self.assertEqual(response.status_code, 404)

    def test_write_endpoints_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.buyer)
        page = client.get(reverse("items:detail", args=[self.item.pk]))
        self.assertEqual(page.status_code, 200)
        token = client.cookies["csrftoken"].value
        blocked = client.post(reverse("bookings:reserve", args=[self.item.pk]), {"request_key": str(uuid.uuid4())})
        self.assertEqual(blocked.status_code, 403)
        allowed = client.post(
            reverse("bookings:reserve", args=[self.item.pk]),
            {"request_key": str(uuid.uuid4())},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(allowed.status_code, 201)

    def test_cancel_and_confirm_endpoints(self):
        reservation = self.make_reservation()
        self.client.force_login(self.buyer)
        confirmed = self.client.post(reverse("bookings:confirm", args=[reservation.pk]))
        self.assertEqual(confirmed.status_code, 200)
        self.assertFalse(confirmed.json()["data"]["seller_confirmed"])
        self.client.force_login(self.seller)
        completed = self.client.post(reverse("bookings:confirm", args=[reservation.pk]))
        self.assertEqual(completed.json()["data"]["status"], "COMPLETED")

        second = self.make_reservation(
            listing=Listing.objects.create(
                seller=self.seller, title="鼠标", description="正常", price="20.00", meeting_place="食堂"
            ),
            buyer=self.buyer,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.post(reverse("bookings:cancel", args=[second.pk])).status_code, 200)
        self.assertEqual(
            self.client.post(reverse("bookings:cancel", args=[uuid.uuid4()])).status_code, 404
        )

    def test_mine_page_requires_login_and_shows_actions(self):
        reservation = self.make_reservation()
        self.assertEqual(self.client.get(reverse("bookings:mine")).status_code, 302)
        self.client.force_login(self.buyer)
        page = self.client.get(reverse("bookings:mine"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "台灯")
        self.assertContains(page, "取消预订")
        self.assertContains(page, "确认已收到")
        self.assertContains(page, reverse("bookings:cancel", args=[reservation.pk]))
        self.assertContains(page, "bookings/booking.js")

    def test_mine_page_hides_actions_for_terminal_reservations(self):
        reservation = self.make_reservation()
        services.cancel(actor=self.buyer, reservation_id=reservation.pk)
        self.client.force_login(self.buyer)
        page = self.client.get(reverse("bookings:mine"))
        self.assertContains(page, "已取消")
        self.assertNotContains(page, "取消预订")

    def test_detail_page_reserve_button_for_visitor_and_owner(self):
        self.client.force_login(self.buyer)
        buyer_page = self.client.get(reverse("items:detail", args=[self.item.pk]))
        self.assertContains(buyer_page, "立即预订")
        self.assertContains(buyer_page, "data-request-key")
        self.assertNotContains(buyer_page, "预订功能待开发")

        self.client.force_login(self.seller)
        owner_page = self.client.get(reverse("items:detail", args=[self.item.pk]))
        self.assertContains(owner_page, "不能预订")

        self.client.logout()
        visitor_page = self.client.get(reverse("items:detail", args=[self.item.pk]))
        self.assertContains(visitor_page, "登录后预订")

    def test_detail_page_allows_rebooking_an_expired_hold_without_worker(self):
        original = self.make_reservation()
        self.client.force_login(self.other)
        detail_url = reverse("items:detail", args=[self.item.pk])
        self.assertNotContains(self.client.get(detail_url), "立即预订")

        self.force_expired(original)
        self.assertContains(self.client.get(detail_url), "立即预订")
        original.refresh_from_db()
        self.assertEqual(original.status, Reservation.Status.ACTIVE)

        response = self.client.post(
            reverse("bookings:reserve", args=[self.item.pk]), {"request_key": str(uuid.uuid4())}
        )
        self.assertEqual(response.status_code, 201)
        original.refresh_from_db()
        self.assertEqual(original.status, Reservation.Status.EXPIRED)

    def test_seller_center_shows_confirmation_entry(self):
        self.make_reservation()
        self.client.force_login(self.seller)
        page = self.client.get(reverse("items:mine"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "确认已交接")
        self.assertContains(page, "买家乙")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("items:mine")), "确认已交接")


@skipUnless(connection.vendor == "postgresql", "真实并发只能使用 PostgreSQL 验证；SQLite 结果不代表行锁行为")
class PostgresReserveRaceTests(TransactionTestCase):
    """在 PostgreSQL 下使用不同连接验证预订竞争。

    在 PostgreSQL 下运行：``DB_ENGINE=postgres manage.py test bookings.PostgresReserveRaceTests``。
    覆盖任务书要求的三类并发：抢单（100 买家 × 10 轮，每轮恰好一条 ACTIVE）、
    取消/确认竞争、到期/确认竞争；只断言合法结果，不依赖线程先后。

    若数据库允许 110 个连接，抢单的 100 名买家同时起跑。默认连接上限的 CI
    分批执行，并为测试连接和 PostgreSQL 的保留连接留出余量。
    """

    def setUp(self):
        User = get_user_model()
        self.seller = User.objects.create_user(username="race-seller", password="RacePass123!")
        self.buyers = [
            User.objects.create_user(username=f"race-buyer-{i}", password="RacePass123!") for i in range(100)
        ]

    def run_parallel(self, tasks):
        barrier = Barrier(len(tasks))

        def wrap(task):
            def runner():
                close_old_connections()
                try:
                    barrier.wait(timeout=30)
                    return task()
                finally:
                    connection.close()

            return runner

        with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            return list(pool.map(lambda runner: runner(), [wrap(task) for task in tasks]))

    def race_batch(self, buyer_ids, listing_id):
        """一批买家栏栅同步后同时抢同一件物品，返回各自的服务状态码。"""
        barrier = Barrier(len(buyer_ids))
        User = get_user_model()

        def compete(buyer_id):
            close_old_connections()
            try:
                buyer = User.objects.get(pk=buyer_id)
                barrier.wait(timeout=30)
                return services.reserve(buyer=buyer, listing_id=listing_id, request_key=uuid.uuid4()).status
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=len(buyer_ids)) as pool:
            return list(pool.map(compete, buyer_ids))

    def test_only_one_buyer_wins_each_round(self):
        buyer_ids = [buyer.pk for buyer in self.buyers]
        with connection.cursor() as cursor:
            cursor.execute("SHOW max_connections")
            connection_limit = int(cursor.fetchone()[0])
        batch_size = len(buyer_ids) if connection_limit >= len(buyer_ids) + 10 else 24
        for round_index in range(10):
            item = Listing.objects.create(
                seller=self.seller, title=f"抢单物品{round_index}", description="并发测试",
                price="10.00", meeting_place="广场",
            )
            results = []
            for start in range(0, len(buyer_ids), batch_size):
                results.extend(self.race_batch(buyer_ids[start : start + batch_size], item.pk))
            self.assertEqual(results.count(201), 1, results)
            self.assertTrue(all(status in (201, 409) for status in results), results)
            self.assertEqual(Reservation.objects.filter(listing_id=item.pk, status="ACTIVE").count(), 1)

    def test_cancel_and_confirm_race_has_legal_outcome(self):
        item = Listing.objects.create(
            seller=self.seller, title="取消确认竞争", description="并发测试", price="10.00", meeting_place="广场",
            status=Listing.Status.RESERVED,
        )
        buyer = self.buyers[0]
        reservation = Reservation.objects.create(
            listing=item, buyer=buyer, request_key=uuid.uuid4(),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        buyer_id, seller_id = buyer.pk, self.seller.pk
        User = get_user_model()

        def task_confirm(user_id):
            return services.confirm(actor=User.objects.get(pk=user_id), reservation_id=reservation.pk).status

        def task_cancel():
            return services.cancel(actor=User.objects.get(pk=buyer_id), reservation_id=reservation.pk).status

        statuses = self.run_parallel([
            lambda: task_confirm(buyer_id),
            lambda: task_confirm(seller_id),
            task_cancel,
        ])
        self.assertTrue(all(status in (200, 409) for status in statuses), statuses)

        reservation.refresh_from_db()
        item.refresh_from_db()
        self.assertIn(reservation.status, (Reservation.Status.COMPLETED, Reservation.Status.CANCELLED), statuses)
        if reservation.status == Reservation.Status.COMPLETED:
            self.assertIsNotNone(reservation.buyer_confirmed_at)
            self.assertIsNotNone(reservation.seller_confirmed_at)
            self.assertEqual(item.status, Listing.Status.COMPLETED)
        else:
            self.assertEqual(item.status, Listing.Status.AVAILABLE)
        self.assertFalse(Reservation.objects.filter(listing=item, status="ACTIVE").exists())

    def test_expiry_and_confirm_race_has_legal_outcome(self):
        item = Listing.objects.create(
            seller=self.seller, title="到期确认竞争", description="并发测试", price="10.00", meeting_place="广场",
            status=Listing.Status.RESERVED,
        )
        buyer = self.buyers[1]
        reservation = Reservation.objects.create(
            listing=item, buyer=buyer, request_key=uuid.uuid4(),
            expires_at=timezone.now() + timedelta(seconds=30),
        )
        buyer_id = buyer.pk
        expires_at = reservation.expires_at
        User = get_user_model()

        def task_confirm():
            return services.confirm(actor=User.objects.get(pk=buyer_id), reservation_id=reservation.pk).status

        def task_expire():
            # 模拟 worker 在到期之后才跑
            return services.expire_due(now=expires_at + timedelta(seconds=1))

        confirm_status, released = self.run_parallel([task_confirm, task_expire])
        self.assertIn(confirm_status, (200, 409))
        self.assertEqual(released, 1)

        reservation.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertEqual(item.status, Listing.Status.AVAILABLE)
        self.assertFalse(Reservation.objects.filter(listing=item, status="ACTIVE").exists())
        if confirm_status == 200:
            self.assertIsNotNone(reservation.buyer_confirmed_at)
