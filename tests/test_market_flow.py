"""Cross-module tests through the same Django endpoints the pages use."""

import re

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Listing, ModerationLog, Reservation


class MarketFlowTests(TestCase):
    password = "Sample-Integration-Pass_28!"

    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.seller = users.create_user(username="flow-seller", password=cls.password)
        cls.staff = users.create_user(
            username="flow-reviewer", password=cls.password, is_staff=True,
        )
        cls.listing = Listing.objects.create(
            seller=cls.seller,
            title="联调用校园二手教材",
            description="从浏览、预订到交接的测试物品",
            price="12.50",
            category=Listing.Category.BOOKS,
            campus="旗山校区",
            meeting_place="图书馆门口",
        )

    def browser(self):
        return Client(enforce_csrf_checks=True)

    def post(self, browser, url, data=None):
        return browser.post(
            url, data or {}, HTTP_X_CSRFTOKEN=browser.cookies["csrftoken"].value,
        )

    def sign_in(self, browser, username):
        url = reverse("accounts:login")
        self.assertEqual(browser.get(url).status_code, 200)
        response = self.post(browser, url, {"username": username, "password": self.password})
        self.assertRedirects(response, reverse("items:list"))

    def register_buyer(self):
        browser = self.browser()
        url = reverse("accounts:register")
        self.assertEqual(browser.get(url).status_code, 200)
        response = self.post(browser, url, {
            "username": "flow-buyer",
            "first_name": "联调买家",
            "password1": self.password,
            "password2": self.password,
        })
        self.assertRedirects(response, reverse("accounts:login"))
        self.sign_in(browser, "flow-buyer")
        return browser

    def reserve_from_detail(self, browser, listing=None):
        listing = listing or self.listing
        response = browser.get(reverse("items:detail", args=[listing.pk]))
        self.assertContains(response, 'data-booking-action="reserve"')
        key = re.search(r'data-request-key="([^"]+)"', response.content.decode())
        self.assertIsNotNone(key)
        result = self.post(
            browser, reverse("bookings:reserve", args=[listing.pk]),
            {"request_key": key.group(1)},
        )
        self.assertEqual(result.status_code, 201, result.content)
        listing.refresh_from_db()
        self.assertEqual(listing.status, Listing.Status.RESERVED)
        return Reservation.objects.get(pk=result.json()["data"]["reservation_id"])

    def test_publish_search_reserve_cancel_and_confirm_work_across_modules(self):
        buyer = self.register_buyer()
        seller = self.browser()
        self.sign_in(seller, self.seller.username)
        create_url = reverse("items:create")
        self.assertContains(seller.get(create_url), 'name="title"')
        response = self.post(seller, create_url, {
            "title": "新发布的联调教材",
            "description": "校内面交",
            "price": "15.00",
            "category": Listing.Category.BOOKS,
            "campus": "旗山校区",
            "meeting_place": "图书馆门口",
        })
        published = Listing.objects.get(title="新发布的联调教材", seller=self.seller)
        detail_url = reverse("items:detail", args=[published.pk])
        self.assertRedirects(response, detail_url)
        search = buyer.get(reverse("items:list"), {"q": "新发布的联调", "category": "BOOKS"})
        self.assertContains(search, detail_url)
        self.assertNotContains(search, self.listing.title)
        held = self.reserve_from_detail(buyer, published)
        buyer_page = buyer.get(reverse("bookings:mine"))
        cancel_url = reverse("bookings:cancel", args=[held.pk])
        self.assertContains(buyer_page, cancel_url)
        self.assertEqual(self.post(buyer, cancel_url).status_code, 200)
        held.refresh_from_db()
        self.assertEqual(held.status, Reservation.Status.CANCELLED)
        published.refresh_from_db()
        self.assertEqual(published.status, Listing.Status.AVAILABLE)

        rebooked = self.reserve_from_detail(buyer, published)
        self.assertNotEqual(held.pk, rebooked.pk)
        confirm_url = reverse("bookings:confirm", args=[rebooked.pk])
        self.assertContains(seller.get(reverse("items:mine")), confirm_url)
        first = self.post(buyer, confirm_url)
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(first.json()["data"]["status"], Reservation.Status.ACTIVE)
        second = self.post(seller, confirm_url)
        self.assertEqual(second.status_code, 200, second.content)
        self.assertEqual(second.json()["data"]["status"], Reservation.Status.COMPLETED)
        published.refresh_from_db()
        rebooked.refresh_from_db()
        self.assertEqual(published.status, Listing.Status.COMPLETED)
        self.assertIsNotNone(rebooked.buyer_confirmed_at)
        self.assertIsNotNone(rebooked.seller_confirmed_at)

    def test_admin_hides_new_reservation_and_buyer_cannot_confirm(self):
        buyer = self.register_buyer()
        held = self.reserve_from_detail(buyer)
        staff = self.browser()
        self.sign_in(staff, self.staff.username)
        self.assertContains(staff.get(reverse("moderation:dashboard")), self.listing.title)
        target = reverse("moderation:hide", args=[self.listing.pk])
        denied = self.post(buyer, target, {"reason": "非管理员操作"})
        self.assertEqual(denied.status_code, 403)
        result = self.post(staff, target, {"reason": "联调隐藏原因"})
        self.assertRedirects(result, reverse("moderation:dashboard"))

        self.listing.refresh_from_db()
        held.refresh_from_db()
        self.assertEqual(self.listing.status, Listing.Status.HIDDEN)
        self.assertEqual(held.status, Reservation.Status.VOID)
        self.assertTrue(ModerationLog.objects.filter(
            listing=self.listing, actor=self.staff, reason="联调隐藏原因",
        ).exists())
        self.assertEqual(buyer.get(reverse("items:detail", args=[self.listing.pk])).status_code, 404)
        self.assertNotContains(buyer.get(reverse("items:list")), self.listing.title)
        expired_action = self.post(buyer, reverse("bookings:confirm", args=[held.pk]))
        self.assertEqual(expired_action.status_code, 409, expired_action.content)
