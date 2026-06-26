import logging

from rest_framework import generics
from rest_framework.exceptions import ValidationError

from .models import HardwareProfile
from .serializers import HardwareProfileSerializer

logger = logging.getLogger("hardware_profiles")


class HardwareProfileListCreateView(generics.ListCreateAPIView):
    queryset = HardwareProfile.objects.all()
    serializer_class = HardwareProfileSerializer

    def perform_create(self, serializer):
        profile_name = self.request.data.get("name", "")
        try:
            instance = serializer.save()
            logger.info(
                "create_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "create_profile",
                    "profile_name": instance.name,
                    "result": "success",
                },
            )
        except ValidationError as exc:
            logger.warning(
                "create_profile",
                extra={
                    "component": "hardware_profiles",
                    "operation": "create_profile",
                    "profile_name": profile_name,
                    "result": "error",
                    "reason": str(exc.detail),
                },
            )
            raise
