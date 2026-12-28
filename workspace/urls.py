from django.urls import path
from rest_framework.routers import DefaultRouter

from workspace import views

router = DefaultRouter()
router.register("watchlists", views.WatchlistViewSet, basename="watchlist")
router.register("layouts", views.ChartLayoutViewSet, basename="layout")

urlpatterns = [
    path("watchlists/<uuid:pk>/items/", views.WatchlistItemsView.as_view(), name="watchlist-items"),
    path("watchlists/<uuid:pk>/items/<str:ticker>/", views.WatchlistItemsView.as_view(), name="watchlist-item"),
    path("watchlists/<uuid:pk>/order/", views.WatchlistOrderView.as_view(), name="watchlist-order"),
    path("layouts/<uuid:layout_pk>/drawings/",
         views.ChartDrawingViewSet.as_view({"get": "list", "post": "create"}), name="drawings"),
    path("layouts/<uuid:layout_pk>/drawings/<uuid:pk>/",
         views.ChartDrawingViewSet.as_view({"get": "retrieve", "put": "update", "patch": "partial_update",
                                            "delete": "destroy"}), name="drawing"),
] + router.urls
