from django.conf import settings
from django.core.mail import mail_admins, send_mail
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from contact.models import ContactMessage


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    subject = serializers.CharField(max_length=160, allow_blank=True, required=False)
    message = serializers.CharField(min_length=10, max_length=4000)
    website = serializers.CharField(required=False, allow_blank=True)  # honeypot: humans leave it empty


class ContactView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "contact"

    def post(self, request):
        s = ContactSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if d.get("website"):  # bot: pretend success, store nothing
            return Response(status=status.HTTP_204_NO_CONTENT)
        msg = ContactMessage.objects.create(
            name=d["name"], email=d["email"], subject=d.get("subject", ""),
            message=d["message"], ip=request.META.get("REMOTE_ADDR"))
        if settings.CONTACT_RECIPIENT:
            send_mail(
                f"[Contact] {msg.subject or 'New message'}",
                f"From: {msg.name} <{msg.email}>\n\n{msg.message}",
                settings.DEFAULT_FROM_EMAIL, [settings.CONTACT_RECIPIENT], fail_silently=True)
        return Response({"received": True}, status=status.HTTP_201_CREATED)
