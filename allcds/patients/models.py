from datetime import date

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.core.files.base import ContentFile
from django.db import models, transaction
from django.db.models import F
from django.db.models.signals import post_delete
from django.dispatch import receiver


class Patient(models.Model):
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField(validators=[MaxValueValidator(date.today)])
    patient_reference = models.CharField("Patient reference", max_length=64, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    referring_clinician = models.CharField(max_length=120, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class Case(models.Model):
    name = models.CharField(max_length=120, blank=True)
    last_cell_number = models.PositiveIntegerField(default=0, editable=False)
    collection_date = models.DateField(null=True, blank=True)

    @property
    def title(self):
        return self.name or f"Case {self.pk}"

    patient = models.ForeignKey(Patient, related_name="cases", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)


class CaseFile(models.Model):
    case = models.ForeignKey(Case, related_name="files", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    is_image = models.BooleanField()
    content = models.BinaryField()
    hem_score = models.FloatField(null=True)
    predicted_class = models.CharField(max_length=3, blank=True)
    model_version = models.CharField(max_length=64, blank=True)
    analysis_error = models.CharField(max_length=200, blank=True)

    cell_number = models.PositiveIntegerField(null=True, editable=False)
    image_path = models.FileField(blank=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["case", "cell_number"], name="unique_number_per_case")
        ]

    @property
    def cell_label(self):
        return f"cell{self.cell_number:02d}" if self.cell_number else ""

    def image_bytes(self):
        if self.image_path:
            with self.image_path.open("rb") as image:
                return image.read()
        return self.content

    def save(self, *args, **kwargs):
        if not self._state.adding or not self.is_image:
            return super().save(*args, **kwargs)
        with transaction.atomic():
            Case.objects.filter(pk=self.case_id).update(last_cell_number=F("last_cell_number") + 1)
            self.cell_number = Case.objects.values_list("last_cell_number", flat=True).get(pk=self.case_id)
            if self.content:
                extension = {"image/png": ".png", "image/jpeg": ".jpg", "image/bmp": ".bmp",
                             "image/webp": ".webp", "image/gif": ".gif"}.get(self.content_type, ".img")
                self.image_path.save(f"cases/{self.case_id}/{self.cell_label}{extension}",
                                     ContentFile(bytes(self.content)), save=False)
                self.content = b""
            return super().save(*args, **kwargs)


@receiver(post_delete, sender=CaseFile)
def remove_deleted_image(sender, instance, using, **kwargs):
    if instance.image_path:
        image = instance.image_path
        transaction.on_commit(lambda: image.storage.delete(image.name), using=using)
