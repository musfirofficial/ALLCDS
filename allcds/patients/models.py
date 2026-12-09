from datetime import date

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models


class Patient(models.Model):
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField(validators=[MaxValueValidator(date.today)])
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class Case(models.Model):
    patient = models.ForeignKey(Patient, related_name="cases", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)


class CaseFile(models.Model):
    case = models.ForeignKey(Case, related_name="files", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    is_image = models.BooleanField()
    content = models.BinaryField()
