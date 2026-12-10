from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Case, Patient


class CaseAccessTests(TestCase):
    def setUp(self):
        super().setUp()
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=directory.name))

    @patch("patients.cases.predict_bytes", return_value=(0.125, "ALL"))
    def test_private_case_uploads(self, predict):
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
        cells = list(case.files.filter(is_image=True).order_by("cell_number"))
        self.assertEqual([cell.cell_label for cell in cells], ["cell01", "cell02"])
        self.assertEqual([cell.hem_score for cell in cells], [0.125, 0.125])
        self.assertTrue(all(cell.image_path.storage.exists(cell.image_path.name) for cell in cells))
        response = self.client.post(reverse("edit_case", args=[case.pk]), {
            "images": SimpleUploadedFile("third.png", image.getvalue())
        }, follow=True)
        files["third.png"] = image.getvalue()
        self.assertContains(response, "cell03")
        self.assertEqual(predict.call_count, 3)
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

    def test_private_case_charts(self):
        users = get_user_model().objects
        owner = users.create_user(username="chart-owner")
        other = users.create_user(username="chart-other")
        patient = Patient.objects.create(full_name="Sample", date_of_birth="2000-01-01", created_by=owner)
        case = Case.objects.create(patient=patient)
        self.client.force_login(owner)
        for kind in ("scores", "composition"):
            url = reverse("case_chart", args=[case.pk, kind])
            self.assertEqual(self.client.get(url).status_code, 404)
        for label, score in [("ALL", 0.1), ("ALL", 0.5), ("HEM", 0.9)]:
            case.files.create(name="sample.png", is_image=True, content=b"", hem_score=score, predicted_class=label)
        report = self.client.get(reverse("case_detail", args=[case.pk]))
        self.assertContains(report, "ALL · 67%")
        self.assertContains(report, "HEM · 33%")
        for kind in ("scores", "composition"):
            url = reverse("case_chart", args=[case.pk, kind])
            self.client.force_login(owner)
            response = self.client.get(url)
            self.assertEqual(response["Content-Type"], "image/png")
            self.assertTrue(response.content.startswith(b"\x89PNG"))
            self.client.force_login(other)
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_owner_can_confirm_case_then_patient_deletion(self):
        owner = get_user_model().objects.create_user(username="record-owner")
        other = get_user_model().objects.create_user(username="other-owner")
        patient = Patient.objects.create(full_name="Test", date_of_birth="2000-01-01", created_by=owner)
        first = Case.objects.create(patient=patient, name="First visit")
        second = Case.objects.create(patient=patient, name="Second visit")
        for case, route, record in [(first, "delete_case", first), (second, "delete_patient", patient)]:
            image = case.files.create(name="cell.bmp", content=b"demo", is_image=True, content_type="image/bmp")
            path = image.image_path
            url = reverse(route, args=[record.pk])
            self.client.force_login(other)
            self.assertEqual(self.client.post(url).status_code, 404)
            self.client.force_login(owner)
            self.assertContains(self.client.get(url), "Cancel")
            self.assertTrue(path.storage.exists(path.name))
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(self.client.post(url).status_code, 302)
            self.assertFalse(path.storage.exists(path.name))
            self.assertFalse(Case.objects.filter(pk=case.pk).exists())
            if route == "delete_case":
                self.assertTrue(Case.objects.filter(pk=second.pk).exists())
        self.assertFalse(Patient.objects.filter(pk=patient.pk).exists())
