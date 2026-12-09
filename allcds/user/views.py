from django.contrib.auth import login
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render

from .forms import SignupForm
from .models import Profile


def signup(request):
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                account = form.save()
                Profile.objects.create(user=account, full_name=form.cleaned_data["full_name"],
                                       email=form.cleaned_data["email"])
        except IntegrityError:
            form.add_error(None, "This username or email is already in use.")
        else:
            login(request, account)
            return redirect("home")
    return render(request, "user/account_form.html", {"form": form, "title": "Create account"})
