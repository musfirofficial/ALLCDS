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

    def test_analysis_is_private_and_skips_completed_images_and_documents(self):
        from unittest.mock import patch

        users = get_user_model().objects
        owner = users.create_user(username="owner")
        other = users.create_user(username="other")
        patient = Patient.objects.create(full_name="Sample", date_of_birth="2000-01-01", created_by=owner)
        case = Case.objects.create(patient=patient)
        for name, is_image in [("cell.png", True), ("notes.txt", False)]:
            case.files.create(name=name, is_image=is_image, content=b"sample", content_type="application/octet-stream")
        url = reverse("analyze_case", args=[case.pk])
        with patch("patients.cases.predict_bytes", return_value=(0.028647, "ALL")) as predict:
            self.client.force_login(other)
            self.assertEqual(self.client.post(url).status_code, 404)
            self.client.force_login(owner)
            self.assertContains(self.client.post(url, follow=True), "0.028647")
            self.client.post(url)
            predict.assert_called_once()
        self.assertIsNone(case.files.get(is_image=False).hem_score)

    def test_report_counts_images_by_outcome(self):
        owner = get_user_model().objects.create_user(username="owner")
        patient = Patient.objects.create(full_name="Demo", date_of_birth="2000-01-01", created_by=owner)
        case = Case.objects.create(patient=patient)
        for label, error in [("ALL", ""), ("HEM", ""), ("", "Unsupported image"), ("", "")]:
            case.files.create(name="cell.bmp", content=b"", is_image=True,
                              predicted_class=label, analysis_error=error)
        case.files.create(name="note.txt", content=b"", is_image=False)
        self.client.force_login(owner)
        response = self.client.get(reverse("case_detail", args=[case.pk]))
        self.assertContains(response, "4 uploaded · 2 analyzed · 1 pending · 1 failed")
        self.assertContains(response, "ALL (1), HEM (1)")

    def test_dashboard_counts_only_owned_cases(self):
        users = get_user_model().objects
        owner = users.create_user(username="owner")
        other = users.create_user(username="other")
        for account in (owner, other):
            patient = Patient.objects.create(full_name=account.username, date_of_birth="2000-01-01", created_by=account)
            for score in (0.1, None):
                case = Case.objects.create(patient=patient)
                case.files.create(name="cell.bmp", is_image=True, content=b"", hem_score=score)
            Case.objects.create(patient=patient)
        self.client.force_login(owner)
        response = self.client.get(reverse("home"))
        for key, value in {"patient_count": 1, "case_count": 3, "pending_count": 1, "report_count": 1}.items():
            self.assertEqual(response.context[key], value)
        self.assertEqual([case.patient.created_by_id for case in response.context["reports"]], [owner.id])

    def test_named_visit_history_edit_and_search(self):
        owner = get_user_model().objects.create_user(username="case-owner")
        patient = Patient.objects.create(full_name="Sample Patient", date_of_birth="2000-01-01", created_by=owner)
        self.client.force_login(owner)
        history = reverse("patient_cases", args=[patient.pk])
        response = self.client.post(history, {"name": "Baseline", "collection_date": "2025-02-01"}, follow=True)
        self.assertContains(response, "Baseline")
        case = Case.objects.get(patient=patient)
        edit = reverse("edit_case", args=[case.pk])
        self.client.post(edit, {"name": "Follow-up", "collection_date": "2025-03-01"})
        self.assertContains(self.client.get(history), "Follow-up")
        self.assertContains(self.client.get(reverse("case_library"), {"q": "Follow"}), "Follow-up")
        self.assertNotContains(self.client.get(reverse("case_library"), {"q": "Baseline"}), "Follow-up")
        other = get_user_model().objects.create_user(username="another-owner")
        self.client.force_login(other)
        self.assertEqual(self.client.post(edit, {"name": "Override"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("case_library")), "Follow-up")
