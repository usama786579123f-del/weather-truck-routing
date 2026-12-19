from django.urls import path

from .views import HealthView, PlanView

urlpatterns = [
    path("plan", PlanView.as_view()),
    path("health", HealthView.as_view()),
]
