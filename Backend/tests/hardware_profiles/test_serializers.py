import pytest

from hardware_profiles.serializers import HardwareProfileSerializer


@pytest.mark.django_db
class TestHardwareProfileSerializer:
    def _valid_data(self, **overrides):
        data = {"name": "4cpu-4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"}
        data.update(overrides)
        return data

    def test_valid_data_gb(self):
        s = HardwareProfileSerializer(data=self._valid_data())
        assert s.is_valid(), s.errors
        profile = s.save()
        assert profile.ram_mb == 4096
        assert profile.name == "4cpu-4gb"

    def test_valid_data_mb(self):
        s = HardwareProfileSerializer(data=self._valid_data(name="2cpu-512mb", ram_value=512, ram_unit="MB"))
        assert s.is_valid(), s.errors
        profile = s.save()
        assert profile.ram_mb == 512

    def test_ram_display_in_output(self):
        s = HardwareProfileSerializer(data=self._valid_data())
        assert s.is_valid()
        profile = s.save()
        out = HardwareProfileSerializer(profile).data
        assert out["ram_display"] == "4 GB"
        assert "ram_value" not in out
        assert "ram_unit" not in out

    def test_missing_name(self):
        data = self._valid_data()
        del data["name"]
        s = HardwareProfileSerializer(data=data)
        assert not s.is_valid()
        assert "name" in s.errors

    def test_invalid_name_uppercase(self):
        s = HardwareProfileSerializer(data=self._valid_data(name="4CPU-4GB"))
        assert not s.is_valid()
        assert "name" in s.errors

    def test_invalid_name_with_space(self):
        s = HardwareProfileSerializer(data=self._valid_data(name="4cpu 4gb"))
        assert not s.is_valid()
        assert "name" in s.errors

    def test_invalid_name_special_chars(self):
        s = HardwareProfileSerializer(data=self._valid_data(name="4cpu@4gb"))
        assert not s.is_valid()
        assert "name" in s.errors

    def test_duplicate_name(self):
        s1 = HardwareProfileSerializer(data=self._valid_data())
        assert s1.is_valid()
        s1.save()
        s2 = HardwareProfileSerializer(data=self._valid_data())
        assert not s2.is_valid()
        assert "name" in s2.errors

    def test_missing_vcpus(self):
        data = self._valid_data()
        del data["vcpus"]
        s = HardwareProfileSerializer(data=data)
        assert not s.is_valid()
        assert "vcpus" in s.errors

    def test_vcpus_zero(self):
        s = HardwareProfileSerializer(data=self._valid_data(vcpus=0))
        assert not s.is_valid()
        assert "vcpus" in s.errors

    def test_vcpus_negative(self):
        s = HardwareProfileSerializer(data=self._valid_data(vcpus=-1))
        assert not s.is_valid()
        assert "vcpus" in s.errors

    def test_vcpus_non_numeric(self):
        s = HardwareProfileSerializer(data=self._valid_data(vcpus="abc"))
        assert not s.is_valid()
        assert "vcpus" in s.errors

    def test_missing_ram_value(self):
        data = self._valid_data()
        del data["ram_value"]
        s = HardwareProfileSerializer(data=data)
        assert not s.is_valid()
        assert "ram_value" in s.errors

    def test_ram_value_zero(self):
        s = HardwareProfileSerializer(data=self._valid_data(ram_value=0))
        assert not s.is_valid()
        assert "ram_value" in s.errors

    def test_ram_value_negative(self):
        s = HardwareProfileSerializer(data=self._valid_data(ram_value=-1))
        assert not s.is_valid()
        assert "ram_value" in s.errors

    def test_ram_unit_invalid(self):
        s = HardwareProfileSerializer(data=self._valid_data(ram_unit="KB"))
        assert not s.is_valid()
        assert "ram_unit" in s.errors

    def test_ram_unit_missing(self):
        data = self._valid_data()
        del data["ram_unit"]
        s = HardwareProfileSerializer(data=data)
        assert not s.is_valid()
        assert "ram_unit" in s.errors

    def test_gb_to_mb_conversion(self):
        s = HardwareProfileSerializer(data=self._valid_data(name="2cpu-2gb", ram_value=2, ram_unit="GB"))
        assert s.is_valid(), s.errors
        profile = s.save()
        assert profile.ram_mb == 2048

    def test_mb_stored_as_is(self):
        s = HardwareProfileSerializer(data=self._valid_data(name="test-256mb", ram_value=256, ram_unit="MB"))
        assert s.is_valid(), s.errors
        profile = s.save()
        assert profile.ram_mb == 256

    # --- Update (PATCH/PUT) ---

    def test_update_ram_gb_converts_to_mb(self):
        from hardware_profiles.models import HardwareProfile
        profile = HardwareProfile.objects.create(name="orig-profile", vcpus=2, ram_mb=2048)
        s = HardwareProfileSerializer(instance=profile, data=self._valid_data(name="orig-profile", ram_value=4, ram_unit="GB"))
        assert s.is_valid(), s.errors
        updated = s.save()
        assert updated.ram_mb == 4096

    def test_update_ram_mb_stored_directly(self):
        from hardware_profiles.models import HardwareProfile
        profile = HardwareProfile.objects.create(name="orig-profile", vcpus=2, ram_mb=2048)
        s = HardwareProfileSerializer(instance=profile, data=self._valid_data(name="orig-profile", ram_value=512, ram_unit="MB"))
        assert s.is_valid(), s.errors
        updated = s.save()
        assert updated.ram_mb == 512

    def test_update_same_name_does_not_fail_uniqueness(self):
        from hardware_profiles.models import HardwareProfile
        profile = HardwareProfile.objects.create(name="same-name", vcpus=2, ram_mb=2048)
        s = HardwareProfileSerializer(instance=profile, data=self._valid_data(name="same-name"))
        assert s.is_valid(), s.errors

    def test_patch_ram_value_without_unit_is_invalid(self):
        from hardware_profiles.models import HardwareProfile
        profile = HardwareProfile.objects.create(name="orig-profile", vcpus=2, ram_mb=2048)
        s = HardwareProfileSerializer(instance=profile, data={"ram_value": 4096}, partial=True)
        assert not s.is_valid()

    def test_patch_ram_unit_without_value_is_invalid(self):
        from hardware_profiles.models import HardwareProfile
        profile = HardwareProfile.objects.create(name="orig-profile", vcpus=2, ram_mb=2048)
        s = HardwareProfileSerializer(instance=profile, data={"ram_unit": "GB"}, partial=True)
        assert not s.is_valid()
