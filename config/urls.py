from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("healthz", lambda r: JsonResponse({"status": "ok"})),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("api/v1/auth/", include("auths.urls")),
    path("api/v1/me/", include("users.urls")),
    path("api/v1/contact/", include("contact.urls")),
    path("api/v1/", include("workspace.urls")),
    path("api/v1/", include("market.urls")),
    path("api/v1/admin/", include("admin_audit.urls")),
]
