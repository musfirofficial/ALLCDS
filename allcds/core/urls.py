from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from patients import cases
from patients.views import add_patient, patient_list
from user.views import signup

urlpatterns = [
    path("patients/<int:patient_id>/cases/", cases.patient_cases, name="patient_cases"),
    path("cases/<int:pk>/", cases.case_detail, name="case_detail"),
    path("case-files/<int:pk>/", cases.case_file, name="case_file"),
    path("patients/", patient_list, name="patient_list"),
    path("patients/add/", add_patient, name="add_patient"),
    path("", TemplateView.as_view(template_name="user/home.html"), name="home"),
    path("signup/", signup, name="signup"),
    path("login/", LoginView.as_view(template_name="user/account_form.html",
                                     extra_context={"title": "Log in"}), name="login"),
    path("logout/", LogoutView.as_view(next_page="home"), name="logout"),
    path("admin/", admin.site.urls),
]
