from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from patients import cases
from patients.views import add_patient, dashboard, patient_list
from user.views import signup

urlpatterns = [
    path("cases/", cases.case_library, name="case_library"),
    path("cases/<int:pk>/edit/", cases.edit_case, name="edit_case"),
    path("patients/<int:patient_id>/cases/", cases.patient_cases, name="patient_cases"),
    path("cases/<int:pk>/", cases.case_detail, name="case_detail"),
    path("cases/<int:pk>/analyze/", cases.analyze_case, name="analyze_case"),
    path("case-files/<int:pk>/", cases.case_file, name="case_file"),
    path("patients/", patient_list, name="patient_list"),
    path("patients/add/", add_patient, name="add_patient"),
    path("", dashboard, name="home"),
    path("signup/", signup, name="signup"),
    path(
        "login/",
        LoginView.as_view(
            template_name="user/account_form.html", extra_context={"title": "Log in"}
        ),
        name="login",
    ),
    path("logout/", LogoutView.as_view(next_page="home"), name="logout"),
    path("admin/", admin.site.urls),
]
