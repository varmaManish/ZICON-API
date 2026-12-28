from django.db import transaction
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from admin_audit import services
from admin_audit.models import AuditLog
from contact.models import ContactMessage
from core.exceptions import ResourceNotFound, ValidationException
from core.permissions import IsAdminRole
from market import tasks
from market.models import Candle, Symbol
from market.serializers import SymbolSerializer
from users.models import User
from users.serializers import UserSerializer


class AdminBase:
    permission_classes = [IsAdminRole]


class SymbolCreateView(AdminBase, generics.ListCreateAPIView):
    serializer_class = SymbolSerializer
    queryset = Symbol.objects.order_by("ticker")

    def perform_create(self, serializer):
        with transaction.atomic():
            sym = serializer.save(activated_at=timezone.now())
            services.audit(self.request, "ADD_SYMBOL", "symbol", sym.id, {"ticker": sym.ticker})
        services.sync_symbol_active(sym)
        services.publish("ingestor:control", {"cmd": "ACTIVATE", "symbol": sym.ticker})


class SymbolDetailView(AdminBase, APIView):
    def patch(self, request, pk):
        sym = Symbol.objects.filter(pk=pk).first()
        if not sym:
            raise ResourceNotFound(message="Symbol not found.")
        before = {"is_active": sym.is_active}
        if "is_active" in request.data:
            sym.is_active = bool(request.data["is_active"])
        if request.data.get("delisted"):
            sym.delisted_at = timezone.now()
        sym.save()
        services.audit(request, "TOGGLE_SYMBOL", "symbol", sym.id,
                       {"before": before, "after": {"is_active": sym.is_active}})
        services.sync_symbol_active(sym)
        services.publish("ingestor:control", {
            "cmd": "ACTIVATE" if sym.is_active and not sym.delisted_at else "DEACTIVATE",
            "symbol": sym.ticker})
        return Response(SymbolSerializer(sym).data)


class UserTierView(AdminBase, APIView):
    def patch(self, request, pk):
        user = User.objects.filter(pk=pk).first()
        if not user:
            raise ResourceNotFound(message="User not found.")
        tier = request.data.get("tier")
        if tier not in User.Tier.values:
            raise ValidationException(message="tier must be FREE or PRO.")
        before = {"tier": user.tier, "tier_expires_at": user.tier_expires_at}
        user.tier = tier
        user.tier_expires_at = request.data.get("tier_expires_at") or None
        user.save(update_fields=["tier", "tier_expires_at"])
        services.audit(request, "SET_TIER", "user", user.id,
                       {"before": str(before), "after": {"tier": tier}})
        services.publish("gateway:control",
                         {"cmd": "KICK", "user_id": str(user.id), "reason": "TIER_CHANGED"})
        return Response(UserSerializer(user).data)


class UserListView(AdminBase, generics.ListAPIView):
    serializer_class = UserSerializer
    queryset = User.objects.order_by("email")


class PurgeNowView(AdminBase, APIView):
    def post(self, request):
        deleted = tasks.purge()
        redis_keys = tasks.trim_redis()
        services.audit(request, "PURGE_NOW", payload={"deleted": deleted, "redis_keys": redis_keys})
        return Response({"deleted": deleted, "redis_keys": redis_keys}, status=status.HTTP_200_OK)


class SystemHealthView(AdminBase, APIView):
    def get(self, request):
        r = services.redis_client()
        try:
            leader = r.get("ingestor:leader")
            mem = r.info("memory").get("used_memory_human")
            hb = {k: r.get(k) for k in r.scan_iter("ingestor:heartbeat:*", count=500)}
            redis_ok = True
        except Exception:
            leader, mem, hb, redis_ok = None, None, {}, False
        return Response({
            "redis_ok": redis_ok, "ingestor_leader": leader, "redis_memory": mem,
            "heartbeats": hb,
            "rows": {"symbols": Symbol.objects.count(), "users": User.objects.count(),
                     "candles": Candle.objects.count()},
        })


class ContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ("id", "name", "email", "subject", "message", "handled", "created_at")
        read_only_fields = ("id", "name", "email", "subject", "message", "created_at")


class ContactMessageListView(AdminBase, generics.ListAPIView):
    """GET /admin/contact-messages/?handled=false  (newest first)"""

    serializer_class = ContactMessageSerializer

    def get_queryset(self):
        qs = ContactMessage.objects.all()
        flag = self.request.query_params.get("handled")
        if flag in ("true", "false"):
            qs = qs.filter(handled=(flag == "true"))
        return qs


class ContactMessageDetailView(AdminBase, APIView):
    """PATCH /admin/contact-messages/<id>/ {handled: bool}"""

    def patch(self, request, pk):
        msg = ContactMessage.objects.filter(pk=pk).first()
        if not msg:
            raise ResourceNotFound(message="Message not found.")
        handled = request.data.get("handled")
        if not isinstance(handled, bool):
            raise ValidationException(message="handled must be true or false.")
        before = msg.handled
        msg.handled = handled
        msg.save(update_fields=["handled"])
        services.audit(request, "HANDLE_CONTACT", "contact_message", msg.pk,
                       {"before": before, "after": handled})
        return Response(ContactMessageSerializer(msg).data)


class AuditLogListView(AdminBase, generics.ListAPIView):
    queryset = AuditLog.objects.select_related("actor")

    def get_serializer_class(self):
        from rest_framework import serializers

        class S(serializers.ModelSerializer):
            actor = serializers.EmailField(source="actor.email")

            class Meta:
                model = AuditLog
                fields = ("id", "actor", "action", "target_type", "target_id",
                          "payload", "ip", "created_at")

        return S
