from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.models import UserPreference
from apps.workspace.models import ChartDrawing, ChartLayout, Watchlist, WatchlistItem
from apps.workspace.quotas import TierLimitExceeded, get_user_quotas
from apps.workspace.serializers import (
    ChartDrawingSerializer,
    ChartLayoutSerializer,
    UserPreferenceSerializer,
    WatchlistItemCreateSerializer,
    WatchlistItemSerializer,
    WatchlistSerializer,
)


class UserPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        return Response(UserPreferenceSerializer(pref, context={"request": request}).data)

    def patch(self, request: Request) -> Response:
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        serializer = UserPreferenceSerializer(
            pref, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class WatchlistListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        qs = Watchlist.objects.filter(user=request.user).prefetch_related("items__symbol").order_by("name")
        return Response(WatchlistSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        tier, quotas = get_user_quotas(request.user)
        current_count = Watchlist.objects.filter(user=request.user).count()
        if current_count >= quotas["max_watchlists"]:
            raise TierLimitExceeded(
                f"{tier} tier allows up to {quotas['max_watchlists']} watchlist(s).",
                tier=tier,
            )

        serializer = WatchlistSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            watchlist = serializer.save(user=request.user)
        except IntegrityError:
            return Response(
                {"detail": "You already have a watchlist with this name."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(WatchlistSerializer(watchlist).data, status=status.HTTP_201_CREATED)


class WatchlistDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request: Request, pk) -> Watchlist:
        return get_object_or_404(
            Watchlist.objects.prefetch_related("items__symbol"),
            pk=pk,
            user=request.user,
        )

    def get(self, request: Request, pk) -> Response:
        return Response(WatchlistSerializer(self.get_object(request, pk)).data)

    def patch(self, request: Request, pk) -> Response:
        watchlist = self.get_object(request, pk)
        serializer = WatchlistSerializer(watchlist, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            serializer.save()
        except IntegrityError:
            return Response(
                {"detail": "You already have a watchlist with this name."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(serializer.data)

    def delete(self, request: Request, pk) -> Response:
        watchlist = self.get_object(request, pk)
        watchlist.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WatchlistItemCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, watchlist_id) -> Response:
        watchlist = get_object_or_404(Watchlist, pk=watchlist_id, user=request.user)
        tier, quotas = get_user_quotas(request.user)

        if watchlist.items.count() >= quotas["max_items_per_watchlist"]:
            raise TierLimitExceeded(
                f"{tier} tier allows up to {quotas['max_items_per_watchlist']} symbols per watchlist.",
                tier=tier,
            )

        serializer = WatchlistItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        symbol = serializer.validated_data["symbol"]
        sort_order = serializer.validated_data["sort_order"]

        item, created = WatchlistItem.objects.get_or_create(
            watchlist=watchlist,
            symbol=symbol,
            defaults={"sort_order": sort_order},
        )
        if not created:
            return Response(
                {"detail": f"'{symbol.ticker}' is already in this watchlist."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(WatchlistItemSerializer(item).data, status=status.HTTP_201_CREATED)


class WatchlistItemDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request: Request, watchlist_id, ticker: str) -> Response:
        watchlist = get_object_or_404(Watchlist, pk=watchlist_id, user=request.user)
        item = get_object_or_404(
            WatchlistItem,
            watchlist=watchlist,
            symbol__ticker__iexact=ticker.strip(),
        )
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChartLayoutListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        qs = ChartLayout.objects.filter(user=request.user).select_related("active_symbol").order_by("-updated_at")
        return Response(ChartLayoutSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        tier, quotas = get_user_quotas(request.user)
        current_count = ChartLayout.objects.filter(user=request.user).count()
        if current_count >= quotas["max_layouts"]:
            raise TierLimitExceeded(
                f"{tier} tier allows up to {quotas['max_layouts']} saved chart layout(s).",
                tier=tier,
            )

        serializer = ChartLayoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        layout = serializer.save(user=request.user)
        return Response(ChartLayoutSerializer(layout).data, status=status.HTTP_201_CREATED)


class ChartLayoutDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request: Request, pk) -> ChartLayout:
        return get_object_or_404(
            ChartLayout.objects.select_related("active_symbol"),
            pk=pk,
            user=request.user,
        )

    def get(self, request: Request, pk) -> Response:
        return Response(ChartLayoutSerializer(self.get_object(request, pk)).data)

    def patch(self, request: Request, pk) -> Response:
        layout = self.get_object(request, pk)
        serializer = ChartLayoutSerializer(
            layout, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request: Request, pk) -> Response:
        layout = self.get_object(request, pk)
        layout.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChartDrawingListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request, layout_id) -> Response:
        layout = get_object_or_404(ChartLayout, pk=layout_id, user=request.user)
        qs = ChartDrawing.objects.filter(layout=layout).select_related("symbol")
        ticker = request.query_params.get("symbol")
        if ticker:
            qs = qs.filter(symbol__ticker__iexact=ticker.strip())
        return Response(ChartDrawingSerializer(qs, many=True).data)

    def post(self, request: Request, layout_id) -> Response:
        layout = get_object_or_404(ChartLayout, pk=layout_id, user=request.user)
        tier, quotas = get_user_quotas(request.user)

        if ChartDrawing.objects.filter(layout=layout).count() >= quotas["max_drawings_per_layout"]:
            raise TierLimitExceeded(
                f"{tier} tier allows up to {quotas['max_drawings_per_layout']} drawings per layout.",
                tier=tier,
            )

        serializer = ChartDrawingSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        drawing = serializer.save(layout=layout)
        return Response(ChartDrawingSerializer(drawing).data, status=status.HTTP_201_CREATED)


class ChartDrawingDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request: Request, layout_id, pk) -> ChartDrawing:
        layout = get_object_or_404(ChartLayout, pk=layout_id, user=request.user)
        return get_object_or_404(
            ChartDrawing.objects.select_related("symbol"),
            pk=pk,
            layout=layout,
        )

    def patch(self, request: Request, layout_id, pk) -> Response:
        drawing = self.get_object(request, layout_id, pk)
        serializer = ChartDrawingSerializer(
            drawing, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request: Request, layout_id, pk) -> Response:
        drawing = self.get_object(request, layout_id, pk)
        drawing.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)