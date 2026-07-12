import pytest
from rest_framework.test import APIClient

from hardware_profiles.models import HardwareProfile


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_profile():
    def _make(name="test-profile", vcpus=2, ram_mb=2048):
        return HardwareProfile.objects.create(name=name, vcpus=vcpus, ram_mb=ram_mb)
    return _make
