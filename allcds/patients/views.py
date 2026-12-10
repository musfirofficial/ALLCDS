from django.contrib.auth.decorators import login_required
from django.db.models import Exists, OuterRef
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.shortcuts import get_object_or_404, redirect, render

from .forms import PatientForm
from .models import Case, CaseFile, Patient


@login_required(login_url="login")
def patient_list(request):
    patients = Patient.objects.filter(created_by=request.user)
    query = request.GET.get("q", "").strip()
    if query:
        patients = patients.filter(full_name__icontains=query)
    return render(request, "patients/list.html", {"patients": patients, "query": query})


@login_required(login_url="login")
def add_patient(request, pk=None):
    patient = get_object_or_404(Patient, pk=pk, created_by=request.user) if pk else None
    form = PatientForm(request.POST if request.method == "POST" else None, instance=patient)
    if request.method == "POST" and form.is_valid():
        patient = form.save(commit=False)
        patient.created_by = request.user
        patient.save()
        return redirect("patient_cases", patient.pk) if pk else redirect("patient_list")
    return render(request, "patients/add.html", {"form": form, "patient": patient})


def dashboard(request):
    if not request.user.is_authenticated:
        return redirect("login")
    patients = Patient.objects.filter(created_by=request.user)
    cases = Case.objects.filter(patient__created_by=request.user)
    images = CaseFile.objects.filter(case_id=OuterRef("pk"), is_image=True)
    cases = cases.annotate(has_images=Exists(images), unfinished=Exists(images.filter(hem_score__isnull=True)))
    completed = cases.filter(has_images=True, unfinished=False)
    context = {
        "patient_count": patients.count(),
        "case_count": cases.count(),
        "pending_count": cases.filter(unfinished=True).count(),
        "report_count": completed.count(),
        "pending_cases": cases.filter(unfinished=True).select_related("patient").order_by("-created_at", "-pk")[:10],
        "reports": completed.select_related("patient").order_by("-created_at", "-pk")[:10],
    }
    return render(request, "user/home.html", context)


@login_required(login_url="login")
@require_http_methods(["GET", "POST"])
def delete_patient(request, pk):
    patient = get_object_or_404(Patient, pk=pk, created_by=request.user)
    if request.method == "POST":
        patient.delete()
        return redirect("patient_list")
    return render(request, "patients/confirm_delete.html", {
        "kind": "patient", "name": patient.full_name,
        "cases": patient.cases.count(), "cancel_url": reverse("patient_cases", args=[pk]),
    })


@login_required(login_url="login")
@require_http_methods(["GET", "POST"])
def delete_case(request, pk):
    case = get_object_or_404(Case, pk=pk, patient__created_by=request.user)
    if request.method == "POST":
        patient_id = case.patient_id
        case.delete()
        return redirect("patient_cases", patient_id)
    return render(request, "patients/confirm_delete.html", {
        "kind": "case", "name": case.title,
        "cancel_url": reverse("case_detail", args=[pk]),
    })
