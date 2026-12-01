"""成员三的模板标签：生成幂等 key、查询物品的有效预订、读取预订时长。"""
import uuid

from django import template
from django.conf import settings
from django.utils import timezone

from core.models import Listing, Reservation

register = template.Library()


@register.simple_tag
def uuid4():
    """页面渲染时生成一次幂等 key，重试同一请求时复用它。"""
    return str(uuid.uuid4())


@register.simple_tag
def can_reserve_listing(listing):
    if listing.status == Listing.Status.AVAILABLE:
        return True
    return listing.status == Listing.Status.RESERVED and Reservation.objects.filter(
        listing=listing, status=Reservation.Status.ACTIVE, expires_at__lte=timezone.now()
    ).exists()


@register.simple_tag
def active_reservation(listing):
    """返回该物品当前的 ACTIVE 预订；没有则返回 None。"""
    return (
        Reservation.objects.filter(listing=listing, status=Reservation.Status.ACTIVE)
        .select_related("buyer")
        .first()
    )


@register.simple_tag
def reservation_ttl_hours():
    """预订保留时长，来自 settings.RESERVATION_TTL_SECONDS，不在前端写死。"""
    seconds = settings.RESERVATION_TTL_SECONDS
    hours = seconds / 3600
    return str(int(hours)) if hours == int(hours) else f"{hours:.1f}"
