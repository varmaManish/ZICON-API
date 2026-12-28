from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from auths.utils import blacklist_all_tokens
from core.tenancy import TenantScopedMixin
from core.tiers import limits_for
from users.models import UserPreference
from users.serializers import PreferenceSerializer, UserSerializer


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def delete(self, request):
        if not request.user.check_password(request.data.get("password", "")):
            return Response(
                {"code": "INVALID_PASSWORD", "message": "Password is incorrect."}, status=400
            )
        request.user.deleted_at = timezone.now()
        request.user.is_active = False
        request.user.save(update_fields=["deleted_at", "is_active"])
        blacklist_all_tokens(request.user)  # sign out everywhere; data is purged after the grace period
        return Response(status=status.HTTP_204_NO_CONTENT)


class LimitsView(APIView):
    def get(self, request):
        return Response({"tier": request.user.tier, "limits": limits_for(request.user.tier)})


class PreferencesView(TenantScopedMixin, APIView):
    def _obj(self, request):
        return UserPreference.objects.get_or_create(user=request.user)[0]

    def get(self, request):
        return Response(PreferenceSerializer(self._obj(request)).data)

    def patch(self, request):
        s = PreferenceSerializer(self._obj(request), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)
