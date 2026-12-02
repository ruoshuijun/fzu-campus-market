from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Listing, Reservation


def listing_data(**overrides):
    data = {
        "title": "二手教材",
        "description": "保存完好",
        "price": "12.30",
        "category": Listing.Category.BOOKS,
        "campus": "旗山校区",
        "meeting_place": "图书馆门口",
    }
    data.update(overrides)
    return data


class ListingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.seller = users.create_user(username="listing-seller")
        cls.buyer = users.create_user(username="listing-buyer")
        cls.item = Listing.objects.create(seller=cls.seller, **listing_data())

    def setUp(self):
        self.client.force_login(self.seller)

    def url(self, action):
        return reverse(f"items:{action}", args=[self.item.pk])

    def test_publish_uses_session_owner_and_preserves_decimal_price(self):
        response = self.client.post(reverse("items:create"), listing_data(
            title="新发布的教材", seller=self.buyer.pk, status=Listing.Status.HIDDEN,
        ))
        item = Listing.objects.get(title="新发布的教材")
        self.assertRedirects(response, reverse("items:detail", args=[item.pk]))
        self.assertEqual(item.seller_id, self.seller.pk)
        self.assertEqual(item.status, Listing.Status.AVAILABLE)
        self.assertEqual(item.price, Decimal("12.30"))

    def test_invalid_publish_displays_errors_without_creating_listing(self):
        bad_data = (
            {"title": " "}, {"title": "书" * 61}, {"description": "书" * 1001},
            {"price": "-0.01"}, {"price": "12.345"}, {"price": "100000"},
            {"category": "unknown"}, {"meeting_place": " "}, {"campus": "校" * 41},
        )
        for invalid in bad_data:
            with self.subTest(invalid=list(invalid)):
                response = self.client.post(reverse("items:create"), listing_data(**invalid))
                self.assertTrue(response.context["form"].errors)
                self.assertEqual(Listing.objects.count(), 1)

    def test_owner_can_edit_take_off_and_relist(self):
        response = self.client.post(self.url("edit"), listing_data(
            title="更新后的教材", seller=self.buyer.pk, status=Listing.Status.HIDDEN,
        ))
        self.assertRedirects(response, self.url("detail"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.title, "更新后的教材")
        self.assertEqual(self.item.seller_id, self.seller.pk)
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

        self.assertRedirects(self.client.post(self.url("take_off")), reverse("items:mine"))
        self.assertEqual(self.client.get(self.url("detail")).status_code, 404)
        self.assertNotContains(self.client.get(reverse("items:list")), self.item.title)
        self.assertContains(self.client.get(reverse("items:mine")), self.item.title)
        self.assertRedirects(self.client.post(self.url("relist")), reverse("items:mine"))
        self.assertContains(self.client.get(reverse("items:list")), self.item.title)

    def test_non_owner_cannot_edit_or_change_listing_status(self):
        self.client.force_login(self.buyer)
        self.assertNotContains(self.client.get(reverse("items:mine")), self.item.title)
        for action in ("edit", "take_off", "relist"):
            with self.subTest(action=action):
                self.assertEqual(self.client.post(self.url(action), listing_data()).status_code, 404)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)

    def test_unauthenticated_and_unprotected_writes_are_rejected(self):
        visitor = Client()
        self.assertEqual(visitor.post(reverse("items:create"), listing_data()).status_code, 302)
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.seller)
        for action in ("take_off", "relist"):
            self.assertEqual(protected.get(self.url(action)).status_code, 405)
            self.assertEqual(protected.post(self.url(action)).status_code, 403)

    def hold(self, *, expired):
        self.item.status = Listing.Status.RESERVED
        self.item.save(update_fields=("status",))
        reservation = Reservation.objects.create(
            listing=self.item, buyer=self.buyer, request_key=uuid4(),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        if expired:
            now = timezone.now()
            Reservation.objects.filter(pk=reservation.pk).update(
                created_at=now - timedelta(hours=2), expires_at=now - timedelta(hours=1),
            )
        return reservation

    def test_live_reservation_blocks_edit_and_take_off(self):
        reservation = self.hold(expired=False)
        self.assertEqual(self.client.get(self.url("edit")).status_code, 409)
        self.assertEqual(self.client.post(self.url("edit"), listing_data()).status_code, 409)
        self.assertEqual(self.client.post(self.url("take_off")).status_code, 409)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.ACTIVE)

    def test_seller_can_edit_after_expiry_without_relying_on_worker(self):
        reservation = self.hold(expired=True)
        self.assertEqual(self.client.get(self.url("edit")).status_code, 200)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.ACTIVE)
        response = self.client.post(self.url("edit"), listing_data(title="到期后修订"))
        self.assertRedirects(response, self.url("detail"))
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertEqual(self.item.status, Listing.Status.AVAILABLE)
        self.assertEqual(self.item.title, "到期后修订")

    def test_take_off_releases_expired_hold_in_same_request(self):
        reservation = self.hold(expired=True)
        self.assertRedirects(self.client.post(self.url("take_off")), reverse("items:mine"))
        reservation.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)
        self.assertEqual(self.item.status, Listing.Status.OFF_SHELF)

    def test_hidden_is_private_and_completed_only_has_public_detail(self):
        for status in (Listing.Status.COMPLETED, Listing.Status.HIDDEN):
            with self.subTest(status=status):
                Listing.objects.filter(pk=self.item.pk).update(status=status)
                self.assertNotContains(self.client.get(reverse("items:list")), self.item.title)
                self.assertEqual(self.client.get(self.url("detail")).status_code,
                                 200 if status == Listing.Status.COMPLETED else 404)
                self.assertEqual(self.client.post(self.url("relist")).status_code, 409)

    def test_search_combines_filters_and_paginates_with_query_intact(self):
        Listing.objects.bulk_create([
            Listing(seller=self.seller, **listing_data(title=f"计算机教材 {i:02d}"))
            for i in range(21)
        ])
        for data in (
            listing_data(title="计算机教材 异校", campus="铜盘校区"),
            listing_data(title="计算机教材 异类", category=Listing.Category.DIGITAL),
            listing_data(title="计算机教材 隐藏", status=Listing.Status.HIDDEN),
        ):
            Listing.objects.create(seller=self.seller, **data)
        url = reverse("items:list")
        filters = {"q": "计算机教材", "category": Listing.Category.BOOKS, "campus": "旗山校区"}
        first = self.client.get(url, filters)
        self.assertEqual(len(first.context["page_obj"]), 20)
        self.assertContains(first, "category=BOOKS")
        self.assertContains(first, "campus=")
        self.assertContains(first, "page=2")
        second = self.client.get(url, dict(filters, page=2))
        self.assertEqual([item.title for item in second.context["page_obj"]], ["计算机教材 00"])


@skipUnless(connection.vendor == "postgresql", "并发状态变更需要 PostgreSQL 行锁")
class ListingReservationRaceTests(TransactionTestCase):
    def test_take_off_racing_reserve_has_exactly_one_winner(self):
        users = get_user_model().objects
        seller = users.create_user(username="race-listing-seller")
        buyer = users.create_user(username="race-listing-buyer")
        item = Listing.objects.create(seller=seller, **listing_data())
        start = Barrier(2, timeout=10)

        def post(user, path, data):
            close_old_connections()
            try:
                client = Client()
                client.force_login(user)
                start.wait()
                return client.post(path, data).status_code
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            off = pool.submit(post, seller, reverse("items:take_off", args=[item.pk]), {})
            hold = pool.submit(post, buyer, reverse("bookings:reserve", args=[item.pk]), {
                "request_key": str(uuid4()),
            })
            status_codes = (off.result(timeout=20), hold.result(timeout=20))

        item.refresh_from_db()
        active_count = item.reservations.filter(status=Reservation.Status.ACTIVE).count()
        if status_codes == (302, 409):
            self.assertEqual((item.status, active_count), (Listing.Status.OFF_SHELF, 0))
        else:
            self.assertEqual(status_codes, (409, 201))
            self.assertEqual((item.status, active_count), (Listing.Status.RESERVED, 1))
