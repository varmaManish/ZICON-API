from django.urls import path

from admin_audit import views

urlpatterns = [
    path("symbols/", views.SymbolCreateView.as_view(), name="admin-symbols"),
    path("symbols/<int:pk>/", views.SymbolDetailView.as_view(), name="admin-symbol"),
    path("users/", views.UserListView.as_view(), name="admin-users"),
    path("users/<uuid:pk>/tier/", views.UserTierView.as_view(), name="admin-user-tier"),
    path("contact-messages/", views.ContactMessageListView.as_view(), name="admin-contact"),
    path("contact-messages/<int:pk>/", views.ContactMessageDetailView.as_view(), name="admin-contact-item"),
    path("purge-now/", views.PurgeNowView.as_view(), name="admin-purge"),
    path("system-health/", views.SystemHealthView.as_view(), name="admin-health"),
    path("audit-log/", views.AuditLogListView.as_view(), name="admin-audit"),
]
