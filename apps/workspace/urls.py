from django.urls import path
from apps.workspace.views import (
    ChartDrawingDetailView,
    ChartDrawingListCreateView,
    ChartLayoutDetailView,
    ChartLayoutListCreateView,
    UserPreferenceView,
    WatchlistDetailView,
    WatchlistItemCreateView,
    WatchlistItemDeleteView,
    WatchlistListCreateView,
)

urlpatterns = [
    path("preferences/", UserPreferenceView.as_view(), name="workspace-preferences"),
    path("watchlists/", WatchlistListCreateView.as_view(), name="workspace-watchlist-list"),
    path("watchlists/<uuid:pk>/", WatchlistDetailView.as_view(), name="workspace-watchlist-detail"),
    path(
        "watchlists/<uuid:watchlist_id>/items/",
        WatchlistItemCreateView.as_view(),
        name="workspace-watchlist-item-create",
    ),
    path(
        "watchlists/<uuid:watchlist_id>/items/<str:ticker>/",
        WatchlistItemDeleteView.as_view(),
        name="workspace-watchlist-item-delete",
    ),
    path("layouts/", ChartLayoutListCreateView.as_view(), name="workspace-layout-list"),
    path("layouts/<uuid:pk>/", ChartLayoutDetailView.as_view(), name="workspace-layout-detail"),
    path(
        "layouts/<uuid:layout_id>/drawings/",
        ChartDrawingListCreateView.as_view(),
        name="workspace-drawing-list",
    ),
    path(
        "layouts/<uuid:layout_id>/drawings/<uuid:pk>/",
        ChartDrawingDetailView.as_view(),
        name="workspace-drawing-detail",
    ),
]