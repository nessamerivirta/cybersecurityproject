from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from .models import Note
from django.db import connection
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.http import HttpResponse
import logging
from django.contrib.auth.signals import user_login_failed

@login_required
def index(request):
    if request.method == "POST":
        title = request.POST.get("title")
        content = request.POST.get("content")
        if title and content:
            Note.objects.create(owner=request.user, title=title, content=content)
            return redirect("index")
    
    # Flaw: Broken Access Control
    # Issue: All users can view each other's notes even if they are not the owner
    notes = Note.objects.all()
    # Fix: Only show notes belonging to the logged-in user
    # notes = Note.objects.filter(owner=request.user)

    search = request.GET.get("search", "")

    if search:
        # Flaw: Injection
        # Issue: Users can manipulate the SQL query through the search bar
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT id FROM notes_note WHERE owner_id = {request.user.id} "
                f"AND title LIKE '%{search}%'"
            )
            ids = [row[0] for row in cursor.fetchall()]

        notes = Note.objects.filter(id__in=ids)

        # Fix: Use Django's filter() method instead of raw SQL
        # notes = Note.objects.filter(owner=request.user, title__icontains=search)

    return render(request, "notes/index.html", {"notes": notes})

def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("index")
    else:
        form = UserCreationForm()

    return render(request, "notes/register.html", {"form": form})

# Fix: Limit failed login attempts
class LimitedLoginView(LoginView):
    template_name = "notes/login.html"

    def post(self, request, *args, **kwargs):
        key = f"attempts_{request.POST.get('username', '')}"
        attempts = cache.get(key, 0)

        if attempts >= 5:
            return HttpResponse("Too many login attempts", status=429)

        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            cache.set(key, attempts + 1, 300)
        else:
            cache.delete(key)

        return response
    
# Flaw: Security Logging and Monitoring Failures
# Issue: Failed login attempts are not logged as security events

# Fix: Log failed login attempts
# def log_failed_login(sender, credentials, request, **kwargs):
#    logging.warning("Failed login attempt: %s", credentials.get("username"))

# user_login_failed.connect(log_failed_login)