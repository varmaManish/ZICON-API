from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import PreconditionFailed, ResourceNotFound, ValidationException
from core.permissions import IsAuthenticatedUser, IsEmailVerified
from core.tenancy import TenantScopedMixin
from market.models import Symbol
from workspace.models import ChartDrawing, ChartLayout, Watchlist, WatchlistItem
from workspace.quotas import enforce_limit
from workspace.serializers import (
    ChartDrawingSerializer, ChartLayoutSerializer, WatchlistSerializer)


class WorkspacePermissionsMixin(TenantScopedMixin):
    """Reads need a login; writes also need a verified email.
    Inherits TenantScopedMixin: every workspace view runs inside the caller's own schema."""

    def get_permissions(self):
        perms = [IsAuthenticatedUser()]
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            perms.append(IsEmailVerified())
        return perms


class WatchlistViewSet(WorkspacePermissionsMixin, viewsets.ModelViewSet):
    serializer_class = WatchlistSerializer
    pagination_class = None

    def get_queryset(self):
        return Watchlist.objects.filter(user=self.request.user).prefetch_related("items__symbol").order_by("name")

    def perform_create(self, serializer):
        user = self.request.user
        with enforce_limit(user, "watchlists", lambda: user.watchlists.count()):
            serializer.save(user=user)


class WatchlistItemsView(WorkspacePermissionsMixin, APIView):
    def _wl(self, request, pk):
        return get_object_or_404(Watchlist, pk=pk, user=request.user)

    def post(self, request, pk):
        wl = self._wl(request, pk)
        sym = Symbol.objects.filter(ticker=str(request.data.get("symbol", "")).upper(), is_active=True).first()
        if not sym:
            raise ResourceNotFound(message="Unknown symbol.")
        with enforce_limit(request.user, "symbols_per_watchlist", lambda: wl.items.count()):
            if wl.items.filter(symbol=sym).exists():
                raise ValidationException(code="ALREADY_IN_WATCHLIST", message="Symbol already in this watchlist.")
            nxt = (wl.items.aggregate(m=Max("sort_order"))["m"] or 0) + 1
            WatchlistItem.objects.create(watchlist=wl, symbol=sym, sort_order=nxt)
        return Response(WatchlistSerializer(wl, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def delete(self, request, pk, ticker):
        wl = self._wl(request, pk)
        deleted, _ = wl.items.filter(symbol__ticker=ticker.upper()).delete()
        if not deleted:
            raise ResourceNotFound(message="Symbol is not in this watchlist.")
        return Response(status=status.HTTP_204_NO_CONTENT)


class WatchlistOrderView(WorkspacePermissionsMixin, APIView):
    def put(self, request, pk):
        wl = get_object_or_404(Watchlist, pk=pk, user=request.user)
        tickers = [str(t).upper() for t in request.data.get("tickers", [])]
        current = {i.symbol.ticker: i for i in wl.items.select_related("symbol")}
        if sorted(tickers) != sorted(current):
            raise ValidationException(message="tickers must list exactly the symbols in the watchlist.")
        with transaction.atomic():
            for pos, t in enumerate(tickers):
                WatchlistItem.objects.filter(pk=current[t].pk).update(sort_order=pos)
        return Response(WatchlistSerializer(wl, context={"request": request}).data)


class ChartLayoutViewSet(WorkspacePermissionsMixin, viewsets.ModelViewSet):
    serializer_class = ChartLayoutSerializer
    pagination_class = None

    def get_queryset(self):
        return ChartLayout.objects.filter(user=self.request.user).select_related("active_symbol").order_by("name")

    @staticmethod
    def _etag(obj):
        return f'"{obj.updated_at.isoformat()}"'

    def perform_create(self, serializer):
        user = self.request.user
        with enforce_limit(user, "layouts", lambda: user.layouts.count()):
            serializer.save(user=user)

    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        r = Response(self.get_serializer(obj).data)
        r["ETag"] = self._etag(obj)
        return r

    def update(self, request, *args, **kwargs):
        with transaction.atomic():
            obj = self.get_queryset().select_for_update(of=("self",)).get(pk=kwargs["pk"])
            sent = request.headers.get("If-Match")
            if sent is None:
                raise PreconditionFailed(code="IF_MATCH_REQUIRED", message="Send If-Match with the layout's ETag.")
            if sent != self._etag(obj):
                raise PreconditionFailed()
            s = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False))
            s.is_valid(raise_exception=True)
            s.save()
            obj.refresh_from_db()
        r = Response(s.data)
        r["ETag"] = self._etag(obj)
        return r


class ChartDrawingViewSet(WorkspacePermissionsMixin, viewsets.ModelViewSet):
    serializer_class = ChartDrawingSerializer
    pagination_class = None

    def _layout(self):
        return get_object_or_404(ChartLayout, pk=self.kwargs["layout_pk"], user=self.request.user)

    def get_queryset(self):
        qs = ChartDrawing.objects.filter(layout=self._layout()).select_related("symbol")
        if self.request.query_params.get("symbol"):
            qs = qs.filter(symbol__ticker=self.request.query_params["symbol"].upper())
        return qs

    def perform_create(self, serializer):
        layout = self._layout()
        sym = serializer.validated_data["symbol"]
        with enforce_limit(self.request.user, "drawings_per_symbol",
                           lambda: ChartDrawing.objects.filter(layout=layout, symbol=sym).count()):
            serializer.save(layout=layout)
