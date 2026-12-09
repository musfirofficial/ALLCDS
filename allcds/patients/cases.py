from django import forms
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import content_disposition_header

from .models import Case, CaseFile, Patient


class MultipleInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFiles(forms.FileField):
    widget = MultipleInput

    def __init__(self, item_field, **kwargs):
        super().__init__(**kwargs)
        self.item_field = item_field

    def clean(self, data, initial=None):
        uploads = data or []
        if sum(upload.size for upload in uploads) > 10 * 1024 * 1024:
            raise forms.ValidationError("Select at most 10 MB per field.")
        return [self.item_field.clean(upload) for upload in uploads]


class CaseForm(forms.Form):
    notes = forms.CharField(required=False, widget=forms.Textarea)
    images = MultipleFiles(forms.ImageField(), required=False)
    documents = MultipleFiles(forms.FileField(), required=False)


@login_required(login_url="login")
def patient_cases(request, patient_id):
    patient = get_object_or_404(Patient, pk=patient_id, created_by=request.user)
    form = CaseForm(request.POST, request.FILES) if request.method == "POST" else CaseForm()
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            case = Case.objects.create(patient=patient, notes=form.cleaned_data["notes"])
            for field in ("images", "documents"):
                for upload in form.cleaned_data[field]:
                    is_image = field == "images"
                    upload.seek(0)
                    CaseFile.objects.create(case=case, name=upload.name, is_image=is_image,
                                            content_type=upload.content_type if is_image else "application/octet-stream",
                                            content=upload.read())
        return redirect("case_detail", case.pk)
    return render(request, "patients/cases.html", {"patient": patient, "form": form})


@login_required(login_url="login")
def case_detail(request, pk):
    case = get_object_or_404(Case, pk=pk, patient__created_by=request.user)
    return render(request, "patients/case.html", {"case": case, "files": case.files.defer("content")})


@login_required(login_url="login")
def case_file(request, pk):
    file = get_object_or_404(CaseFile, pk=pk, case__patient__created_by=request.user)
    inline = file.is_image and file.content_type in ("image/png", "image/jpeg", "image/bmp", "image/webp")
    response = HttpResponse(file.content, content_type=file.content_type if inline else "application/octet-stream")
    response["Content-Disposition"] = content_disposition_header(not inline, file.name)
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "sandbox"
    return response
