from django.contrib.auth.decorators import login_required
from django.db.models import Exists, OuterRef
from django.shortcuts import redirect, render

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
def add_patient(request):
    form = PatientForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        patient = form.save(commit=False)
        patient.created_by = request.user
        patient.save()
        return redirect("patient_list")
    return render(request, "patients/add.html", {"form": form})


def dashboard(request):
    context = {}
    if request.user.is_authenticated:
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
