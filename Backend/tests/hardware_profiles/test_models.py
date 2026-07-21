import pytest
from django.core.exceptions import ValidationError

from hardware_profiles.models import HardwareProfile


@pytest.mark.django_db
class TestHardwareProfileModel:
    def test_create_valid_profile(self):
        profile = HardwareProfile.objects.create(name="2cpu-4gb", vcpus=2, ram_mb=4096)
        assert profile.id is not None
        assert profile.name == "2cpu-4gb"
        assert profile.vcpus == 2
        assert profile.ram_mb == 4096

    def test_ram_display_in_gb(self):
        profile = HardwareProfile(name="4cpu-4gb", vcpus=4, ram_mb=4096)
        assert profile.ram_display == "4 GB"

    def test_ram_display_1gb(self):
        profile = HardwareProfile(name="2cpu-1gb", vcpus=2, ram_mb=1024)
        assert profile.ram_display == "1 GB"

    def test_ram_display_in_mb(self):
        profile = HardwareProfile(name="2cpu-512mb", vcpus=2, ram_mb=512)
        assert profile.ram_display == "512 MB"

    def test_ram_display_non_round_gb(self):
        profile = HardwareProfile(name="test-1", vcpus=1, ram_mb=1536)
        assert profile.ram_display == "1536 MB"

    def test_name_must_be_unique(self, make_profile):
        make_profile(name="2cpu-2gb")
        with pytest.raises(Exception):
            HardwareProfile.objects.create(name="2cpu-2gb", vcpus=2, ram_mb=2048)

    def test_name_validation_rejects_uppercase(self):
        profile = HardwareProfile(name="2CPU-4GB", vcpus=2, ram_mb=4096)
        with pytest.raises(ValidationError):
            profile.full_clean()

    def test_name_validation_rejects_spaces(self):
        profile = HardwareProfile(name="2cpu 4gb", vcpus=2, ram_mb=4096)
        with pytest.raises(ValidationError):
            profile.full_clean()

    def test_name_validation_rejects_special_chars(self):
        profile = HardwareProfile(name="2cpu@4gb", vcpus=2, ram_mb=4096)
        with pytest.raises(ValidationError):
            profile.full_clean()

    def test_name_validation_allows_single_char(self):
        profile = HardwareProfile(name="a", vcpus=1, ram_mb=1024)
        profile.full_clean()

    def test_name_validation_allows_slug_format(self):
        profile = HardwareProfile(name="4cpu-8gb", vcpus=4, ram_mb=8192)
        profile.full_clean()

    def test_default_ordering_is_alphabetical(self, make_profile):
        make_profile(name="z-profile")
        make_profile(name="a-profile")
        make_profile(name="m-profile")
        names = list(HardwareProfile.objects.values_list("name", flat=True))
        assert names == ["a-profile", "m-profile", "z-profile"]

    def test_str_returns_name(self):
        profile = HardwareProfile(name="test-p", vcpus=1, ram_mb=512)
        assert str(profile) == "test-p"
