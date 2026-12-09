from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import PatientForm
from .models import Patient


@login_required(login_url="login")
def patient_list(request):
    patients = Patient.objects.filter(created_by=request.user)
    return render(request, "patients/list.html", {"patients": patients})


@login_required(login_url="login")
def add_patient(request):
    form = PatientForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        patient = form.save(commit=False)
        patient.created_by = request.user
        patient.save()
        return redirect("patient_list")
    return render(request, "patients/add.html", {"form": form})
