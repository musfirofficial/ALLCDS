from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Patient


class PatientTests(TestCase):
    def test_each_account_sees_only_its_patients(self):
        users = get_user_model().objects
        first = users.create_user(username="first")
        second = users.create_user(username="second")
        self.client.force_login(first)
        response = self.client.post(reverse("add_patient"), {
            "full_name": "Example Patient", "date_of_birth": "2000-02-01",
            "created_by": second.pk,
        }, follow=True)
        self.assertContains(response, "Example Patient")
        self.assertEqual(Patient.objects.get().created_by, first)
        self.client.force_login(second)
        self.assertNotContains(self.client.get(reverse("patient_list")), "Example Patient")

    def test_login_required(self):
        for page in ("patient_list", "add_patient"):
            url = reverse(page)
            self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_future_birth_date(self):
        self.client.force_login(get_user_model().objects.create_user(username="first"))
        response = self.client.post(reverse("add_patient"), {
            "full_name": "Example Patient", "date_of_birth": date.today() + timedelta(days=1),
        })
        self.assertIn("date_of_birth", response.context["form"].errors)
        self.assertFalse(Patient.objects.exists())
