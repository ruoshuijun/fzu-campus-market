from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


User = get_user_model()


class RegistrationTests(TestCase):
    def test_registration_creates_student_with_nickname_and_login_works(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newstudent",
                "first_name": "小福",
                "password1": "FzuMarket!2026",
                "password2": "FzuMarket!2026",
            },
        )

        self.assertRedirects(response, reverse("accounts:login"))
        user = User.objects.get(username="newstudent")
        self.assertEqual(user.first_name, "小福")
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password("FzuMarket!2026"))

        response = self.client.post(
            reverse("accounts:login"),
            {"username": "newstudent", "password": "FzuMarket!2026"},
            follow=True,
        )
        self.assertRedirects(response, reverse("items:list"))
        self.assertTrue(response.context["user"].is_authenticated)

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user(username="taken", password="FzuMarket!2026")

        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "taken",
                "first_name": "新昵称",
                "password1": "FzuMarket!2026",
                "password2": "FzuMarket!2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("username", response.context["form"].errors)
        self.assertEqual(User.objects.filter(username="taken").count(), 1)

    def test_password_mismatch_is_rejected(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newstudent",
                "first_name": "小福",
                "password1": "FzuMarket!2026",
                "password2": "Different!2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.filter(username="newstudent").exists())

    def test_weak_password_is_rejected(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newstudent",
                "first_name": "小福",
                "password1": "12345",
                "password2": "12345",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.filter(username="newstudent").exists())

    def test_registration_does_not_accept_privilege_fields(self):
        self.client.post(
            reverse("accounts:register"),
            {
                "username": "newstudent",
                "first_name": "小福",
                "password1": "FzuMarket!2026",
                "password2": "FzuMarket!2026",
                "is_staff": "true",
                "is_superuser": "true",
            },
        )

        user = User.objects.get(username="newstudent")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)


class LoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student", password="FzuMarket!2026")

    def test_invalid_password_shows_error_and_keeps_guest_logged_out(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "student", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_accepts_safe_next_url(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "student",
                "password": "FzuMarket!2026",
                "next": reverse("items:list"),
            },
        )

        self.assertRedirects(response, reverse("items:list"))
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(self.user.pk))

    def test_login_rejects_external_next_url(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "student",
                "password": "FzuMarket!2026",
                "next": "https://evil.example/collect",
            },
        )

        self.assertRedirects(response, reverse("items:list"))


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="student", password="FzuMarket!2026", first_name="旧昵称"
        )

    def test_guest_is_redirected_to_login_before_viewing_or_changing_profile(self):
        response = self.client.post(
            reverse("accounts:profile"),
            {"first_name": "不应保存"},
        )

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('accounts:profile')}",
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "旧昵称")

    def test_user_can_update_nickname_but_not_username_or_privileges(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "  新昵称  ",
                "username": "attacker-name",
                "is_staff": "true",
                "is_superuser": "true",
                "password": "attacker-password",
            },
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "新昵称")
        self.assertEqual(self.user.username, "student")
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertTrue(self.user.check_password("FzuMarket!2026"))

    def test_nickname_is_limited_to_30_characters(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:profile"),
            {"first_name": "昵称" * 16},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("first_name", response.context["form"].errors)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "旧昵称")


class LogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student", password="FzuMarket!2026")
        self.client.force_login(self.user)

    def test_logout_is_post_only(self):
        response = self.client.get(reverse("accounts:logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_requires_csrf_and_ends_session(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)

        forbidden = client.post(reverse("accounts:logout"))
        self.assertEqual(forbidden.status_code, 403)

        client.get(reverse("accounts:profile"))
        csrf_token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("accounts:logout"),
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertRedirects(response, reverse("items:list"))
        self.assertNotIn("_auth_user_id", client.session)
        self.assertRedirects(
            client.get(reverse("accounts:profile")),
            f"{reverse('accounts:login')}?next={reverse('accounts:profile')}",
        )
