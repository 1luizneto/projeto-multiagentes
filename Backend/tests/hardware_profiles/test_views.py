from unittest.mock import MagicMock, patch

import pytest

from hardware_profiles.services import HardwareDetectionError

URL = "/api/v1/hardware-profiles/"
HOST_INFO_URL = "/api/v1/hardware-profiles/host-info/"

HOST_4CPU_8GB = {
    "vcpus": 4,
    "ram_total_mb": 8192,
    "ram_reserve_mb": 819,
    "ram_usable_mb": 7373,
}


def mock_host(vcpus=4, ram_total_mb=8192, ram_reserve_mb=819, ram_usable_mb=7373):
    return {
        "vcpus": vcpus,
        "ram_total_mb": ram_total_mb,
        "ram_reserve_mb": ram_reserve_mb,
        "ram_usable_mb": ram_usable_mb,
    }


def valid_payload(**overrides):
    data = {"name": "4cpu-4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"}
    data.update(overrides)
    return data


@pytest.mark.django_db
class TestCreateHardwareProfile:
    def test_create_returns_201(self, api_client):
        response = api_client.post(URL, valid_payload(), format="json")
        assert response.status_code == 201

    def test_create_response_fields(self, api_client):
        response = api_client.post(URL, valid_payload(), format="json")
        data = response.json()
        assert data["name"] == "4cpu-4gb"
        assert data["vcpus"] == 4
        assert data["ram_display"] == "4 GB"
        assert "id" in data
        assert "created_at" in data
        assert "ram_value" not in data
        assert "ram_unit" not in data

    def test_create_duplicate_name_returns_400(self, api_client):
        api_client.post(URL, valid_payload(), format="json")
        response = api_client.post(URL, valid_payload(), format="json")
        assert response.status_code == 400
        assert "name" in response.json()

    def test_create_invalid_name_format_returns_400(self, api_client):
        response = api_client.post(URL, valid_payload(name="Invalid Name"), format="json")
        assert response.status_code == 400
        assert "name" in response.json()

    def test_create_vcpus_zero_returns_400(self, api_client):
        response = api_client.post(URL, valid_payload(vcpus=0), format="json")
        assert response.status_code == 400
        assert "vcpus" in response.json()

    def test_create_vcpus_negative_returns_400(self, api_client):
        response = api_client.post(URL, valid_payload(vcpus=-2), format="json")
        assert response.status_code == 400
        assert "vcpus" in response.json()

    def test_create_invalid_ram_unit_returns_400(self, api_client):
        response = api_client.post(URL, valid_payload(ram_unit="TB"), format="json")
        assert response.status_code == 400
        assert "ram_unit" in response.json()

    def test_create_ram_value_zero_returns_400(self, api_client):
        response = api_client.post(URL, valid_payload(ram_value=0), format="json")
        assert response.status_code == 400
        assert "ram_value" in response.json()

    def test_create_profile_persisted(self, api_client):
        from hardware_profiles.models import HardwareProfile
        api_client.post(URL, valid_payload(), format="json")
        assert HardwareProfile.objects.filter(name="4cpu-4gb").exists()

    def test_create_ram_mb_stored_correctly(self, api_client):
        from hardware_profiles.models import HardwareProfile
        api_client.post(URL, valid_payload(name="2cpu-2gb", ram_value=2, ram_unit="GB"), format="json")
        profile = HardwareProfile.objects.get(name="2cpu-2gb")
        assert profile.ram_mb == 2048


@pytest.mark.django_db
class TestListHardwareProfiles:
    def test_list_empty_returns_200(self, api_client):
        response = api_client.get(URL)
        assert response.status_code == 200
        assert response.json() == []

    def test_list_returns_all_profiles(self, api_client, make_profile):
        make_profile(name="a-profile")
        make_profile(name="b-profile")
        make_profile(name="c-profile")
        response = api_client.get(URL)
        assert response.status_code == 200
        assert len(response.json()) == 3

    def test_list_alphabetical_order(self, api_client, make_profile):
        make_profile(name="z-profile")
        make_profile(name="a-profile")
        make_profile(name="m-profile")
        names = [p["name"] for p in api_client.get(URL).json()]
        assert names == ["a-profile", "m-profile", "z-profile"]

    def test_list_profile_fields(self, api_client, make_profile):
        make_profile(name="2cpu-4gb", vcpus=2, ram_mb=4096)
        data = api_client.get(URL).json()[0]
        assert data["name"] == "2cpu-4gb"
        assert data["vcpus"] == 2
        assert data["ram_display"] == "4 GB"
        assert "id" in data
        assert "created_at" in data


@pytest.mark.django_db
class TestCreateHardwareProfileHardwareValidation:
    PATCH = "hardware_profiles.views.get_host_hardware"

    def test_create_within_limits_returns_201(self, api_client):
        with patch(self.PATCH, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.post(
                URL,
                {"name": "1cpu-512mb", "vcpus": 1, "ram_value": 512, "ram_unit": "MB"},
                format="json",
            )
        assert response.status_code == 201

    def test_create_exactly_at_vcpu_limit_returns_201(self, api_client):
        with patch(self.PATCH, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.post(
                URL,
                {"name": "4cpu-1gb", "vcpus": 4, "ram_value": 1, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 201

    def test_create_vcpus_exceeds_host_returns_400(self, api_client):
        with patch(self.PATCH, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.post(
                URL,
                {"name": "8cpu-1gb", "vcpus": 8, "ram_value": 1, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 400
        assert "vcpus" in response.json()

    def test_create_vcpus_exceeds_host_message_includes_available(self, api_client):
        with patch(self.PATCH, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.post(
                URL,
                {"name": "8cpu-1gb", "vcpus": 8, "ram_value": 1, "ram_unit": "GB"},
                format="json",
            )
        assert "4" in str(response.json()["vcpus"])

    def test_create_ram_exceeds_usable_returns_400(self, api_client):
        with patch(self.PATCH, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.post(
                URL,
                {"name": "2cpu-8gb", "vcpus": 2, "ram_value": 8192, "ram_unit": "MB"},
                format="json",
            )
        assert response.status_code == 400
        assert "ram_value" in response.json()

    def test_create_ram_exceeds_usable_message_includes_available(self, api_client):
        with patch(self.PATCH, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.post(
                URL,
                {"name": "2cpu-8gb", "vcpus": 2, "ram_value": 8192, "ram_unit": "MB"},
                format="json",
            )
        assert "7373" in str(response.json()["ram_value"])

    def test_create_when_detection_fails_returns_503(self, api_client):
        with patch(self.PATCH, side_effect=HardwareDetectionError()):
            response = api_client.post(
                URL,
                {"name": "1cpu-1gb", "vcpus": 1, "ram_value": 1, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 503

    def test_create_when_detection_fails_logs_error(self, api_client):
        with patch(self.PATCH, side_effect=HardwareDetectionError()):
            with patch("hardware_profiles.views.logger") as mock_logger:
                api_client.post(
                    URL,
                    {"name": "1cpu-1gb", "vcpus": 1, "ram_value": 1, "ram_unit": "GB"},
                    format="json",
                )
        mock_logger.error.assert_called_once()
        call_extra = mock_logger.error.call_args[1]["extra"]
        assert call_extra["result"] == "error"
        assert call_extra["operation"] == "create_profile"

    def test_create_when_detection_fails_profile_not_created(self, api_client):
        from hardware_profiles.models import HardwareProfile

        with patch(self.PATCH, side_effect=HardwareDetectionError()):
            api_client.post(
                URL,
                {"name": "1cpu-1gb", "vcpus": 1, "ram_value": 1, "ram_unit": "GB"},
                format="json",
            )
        assert not HardwareProfile.objects.filter(name="1cpu-1gb").exists()

    def test_format_validation_runs_before_hardware_check(self, api_client):
        with patch(self.PATCH, return_value=mock_host()) as mock_hw:
            response = api_client.post(
                URL,
                {"name": "INVÁLIDO", "vcpus": 0, "ram_value": -1, "ram_unit": "KB"},
                format="json",
            )
        assert response.status_code == 400
        mock_hw.assert_not_called()


@pytest.mark.django_db
class TestHostInfoView:
    def test_get_host_info_returns_200(self, api_client):
        with patch(
            "hardware_profiles.views.get_host_hardware", return_value=mock_host()
        ):
            response = api_client.get(HOST_INFO_URL)
        assert response.status_code == 200

    def test_get_host_info_fields(self, api_client):
        with patch(
            "hardware_profiles.views.get_host_hardware", return_value=mock_host()
        ):
            data = api_client.get(HOST_INFO_URL).json()
        assert data["vcpus"] == 4
        assert data["ram_total_mb"] == 8192
        assert data["ram_reserve_mb"] == 819
        assert data["ram_usable_mb"] == 7373

    def test_get_host_info_when_detection_fails_returns_503(self, api_client):
        with patch(
            "hardware_profiles.views.get_host_hardware",
            side_effect=HardwareDetectionError(),
        ):
            response = api_client.get(HOST_INFO_URL)
        assert response.status_code == 503

    def test_get_host_info_when_detection_fails_logs_error(self, api_client):
        with patch(
            "hardware_profiles.views.get_host_hardware",
            side_effect=HardwareDetectionError(),
        ):
            with patch("hardware_profiles.views.logger") as mock_logger:
                api_client.get(HOST_INFO_URL)
        mock_logger.error.assert_called_once()
        call_extra = mock_logger.error.call_args[1]["extra"]
        assert call_extra["result"] == "error"
        assert call_extra["operation"] == "get_host_info"
