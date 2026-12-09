from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Profile


class AccountTests(TestCase):
    def test_signup_logout_and_login(self):
        password = "Demo-Account-4581"
        data = {"username": "learner", "full_name": "Demo Learner", "email": "Demo@example.com",
                "password1": password, "password2": password}
        response = self.client.post("/signup/", data, follow=True)
        self.assertContains(response, "Signed in as learner")
        profile = Profile.objects.get(email="demo@example.com")
        self.assertTrue(profile.user.check_password(password))
        self.assertEqual(profile.full_name, "Demo Learner")
        self.assertContains(self.client.post("/logout/", follow=True), "Create account")
        self.assertContains(self.client.post("/login/", {"username": "learner", "password": password},
                                             follow=True), "Signed in as learner")
        data["username"] = "another"
        self.assertContains(self.client.post("/signup/", data), "already uses this email")
        self.assertEqual(get_user_model().objects.count(), 1)
