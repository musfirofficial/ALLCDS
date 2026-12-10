from datetime import date

from django import forms
from django.db.models import Count, Q, F
from django.contrib import messages
from django.views.decorators.http import require_POST

from allcds.classifier import MODEL_VERSION, predict_bytes
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import content_disposition_header

from .charts import interactive_scores
from .models import Case, CaseFile, Patient


INLINE_TYPES = ("image/png", "image/jpeg", "image/bmp", "image/webp")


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
    name = forms.CharField(label="Case name", max_length=120, required=False)
    collection_date = forms.DateField(label="Sample collection date", required=False,
                                      initial=date.today, widget=forms.DateInput(attrs={"type": "date"}))

    notes = forms.CharField(required=False, widget=forms.Textarea)
    images = MultipleFiles(forms.ImageField(), required=False)
    documents = MultipleFiles(forms.FileField(), required=False)


def save_uploads(case, form):
    image_ids = []
    for field in ("images", "documents"):
        for upload in form.cleaned_data[field]:
            is_image = field == "images"
            upload.seek(0)
            file = CaseFile.objects.create(case=case, name=upload.name, is_image=is_image,
                                    content_type=upload.content_type if is_image else "application/octet-stream",
                                    content=upload.read())
            if is_image:
                image_ids.append(file.pk)
    return image_ids


@login_required(login_url="login")
def patient_cases(request, patient_id):
    patient = get_object_or_404(Patient, pk=patient_id, created_by=request.user)
    form = CaseForm(request.POST, request.FILES) if request.method == "POST" else CaseForm()
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            case = Case.objects.create(patient=patient, **{key: form.cleaned_data[key] for key in ("name", "collection_date", "notes")})
            image_ids = save_uploads(case, form)
        if image_ids:
            score_pending(request, case.files.filter(pk__in=image_ids))
        return redirect("case_detail", case.pk)
    visits = patient.cases.annotate(
        analyzed=Count("files", filter=Q(files__is_image=True, files__hem_score__isnull=False)),
        all_cells=Count("files", filter=Q(files__is_image=True, files__predicted_class="ALL")),
        images=Count("files", filter=Q(files__is_image=True)),
    ).order_by(F("collection_date").asc(nulls_last=True), "pk")
    return render(request, "patients/cases.html", {"patient": patient, "form": form, "visits": visits})


@login_required(login_url="login")
def case_detail(request, pk):
    case = get_object_or_404(Case, pk=pk, patient__created_by=request.user)
    files = list(case.files.defer("content").order_by("pk"))
    images = [file for file in files if file.is_image]
    all_count = sum(image.predicted_class == "ALL" for image in images)
    hem_count = sum(image.predicted_class == "HEM" for image in images)
    analyzed = all_count + hem_count
    failed = sum(bool(image.analysis_error) and not image.predicted_class for image in images)
    report = {
        "total": len(images), "analyzed": analyzed, "failed": failed,
        "pending": len(images) - analyzed - failed, "all": all_count, "hem": hem_count,
    }
    return render(request, "patients/case.html", {"case": case, "files": files, "report": report, "inline_types": INLINE_TYPES, "score_plot": interactive_scores(images)})


@login_required(login_url="login")
def case_file(request, pk):
    file = get_object_or_404(CaseFile, pk=pk, case__patient__created_by=request.user)
    inline = file.is_image and file.content_type in INLINE_TYPES
    response = HttpResponse(file.image_bytes(), content_type=file.content_type if inline else "application/octet-stream")
    response["Content-Disposition"] = content_disposition_header(not inline, file.name)
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "sandbox"
    return response


@login_required(login_url="login")
@require_POST
def analyze_case(request, pk):
    case = get_object_or_404(Case, pk=pk, patient__created_by=request.user)
    pending = case.files.filter(is_image=True, hem_score__isnull=True)
    score_pending(request, pending)
    return redirect("case_detail", case.pk)


def score_pending(request, pending):
    for image in pending.iterator(chunk_size=1):
        try:
            score, label = predict_bytes(image.image_bytes())
        except (ImportError, OSError):
            messages.error(request, "Model unavailable. Start Django with the inference extra and check the model files.")
            break
        except ValueError as error:
            pending.filter(pk=image.pk).update(analysis_error=str(error)[:200])
        else:
            pending.filter(pk=image.pk).update(hem_score=score, predicted_class=label,
                                               model_version=MODEL_VERSION, analysis_error="")

@login_required(login_url="login")
def edit_case(request, pk):
    case = get_object_or_404(Case, pk=pk, patient__created_by=request.user)
    fields = ("name", "collection_date", "notes")
    form = CaseForm(request.POST, request.FILES) if request.method == "POST" else CaseForm(
        initial={key: getattr(case, key) for key in fields})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            for key in fields:
                setattr(case, key, form.cleaned_data[key])
            case.save(update_fields=fields)
            image_ids = save_uploads(case, form)
        if image_ids:
            score_pending(request, case.files.filter(pk__in=image_ids))
        return redirect("case_detail", case.pk)
    return render(request, "patients/edit_case.html", {"case": case, "form": form})


@login_required(login_url="login")
def case_library(request):
    query = request.GET.get("q", "").strip()
    cases = Case.objects.filter(patient__created_by=request.user).select_related("patient")
    if query:
        cases = cases.filter(Q(name__icontains=query) | Q(patient__full_name__icontains=query))
    return render(request, "patients/library.html", {"cases": cases.order_by("-created_at"), "query": query})
