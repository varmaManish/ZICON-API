from django.contrib import admin
from django.http import HttpRequest, JsonResponse
from django.urls import path ,include




urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/",include("apps.market.urls")),\
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/workspace/", include("apps.workspace.urls")),
]