from io import BytesIO

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Case, Patient


class CaseAccessTests(TestCase):
    def test_private_case_uploads(self):
        users = get_user_model().objects
        owner = users.create_user(username="owner")
        other = users.create_user(username="other")
        patient = Patient.objects.create(full_name="Sample", date_of_birth="2000-01-01", created_by=owner)
        create = reverse("patient_cases", args=[patient.pk])
        self.client.force_login(owner)
        image = BytesIO()
        Image.new("RGB", (2, 2)).save(image, "PNG")
        files = {"a.png": image.getvalue(), "b.png": image.getvalue(), "report.txt": b"Sample"}
        response = self.client.post(create, {
            "images": [SimpleUploadedFile(name, files[name]) for name in ("a.png", "b.png")],
            "documents": SimpleUploadedFile("report.txt", files["report.txt"]),
        }, follow=True)
        self.assertContains(response, "report.txt")
        case = Case.objects.get()
        self.assertEqual(case.files.count(), 3)
        for file in case.files.all():
            url = reverse("case_file", args=[file.pk])
            self.assertEqual(self.client.get(url).content, files[file.name])
        self.client.force_login(other)
        self.assertEqual(self.client.post(create, {"notes": "unauthorized"}).status_code, 404)
        self.assertEqual(Case.objects.count(), 1)
        self.assertEqual(self.client.get(reverse("case_detail", args=[case.pk])).status_code, 404)
        for file in case.files.all():
            self.assertEqual(self.client.get(reverse("case_file", args=[file.pk])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
