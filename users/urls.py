from django.urls import path

from users import views

urlpatterns = [
    path("", views.MeView.as_view(), name="me"),
    path("limits/", views.LimitsView.as_view(), name="me-limits"),
    path("preferences/", views.PreferencesView.as_view(), name="me-preferences"),
]
