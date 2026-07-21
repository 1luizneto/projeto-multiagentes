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


DETAIL_URL = "/api/v1/hardware-profiles/{}/"
PATCH_HW = "hardware_profiles.views.get_host_hardware"


@pytest.mark.django_db
class TestRetrieveHardwareProfile:
    def test_get_detail_returns_200(self, api_client, make_profile):
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        response = api_client.get(DETAIL_URL.format(profile.pk))
        assert response.status_code == 200

    def test_get_detail_fields(self, api_client, make_profile):
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        data = api_client.get(DETAIL_URL.format(profile.pk)).json()
        assert data["name"] == "2cpu-2gb"
        assert data["vcpus"] == 2
        assert data["ram_display"] == "2 GB"
        assert "id" in data
        assert "created_at" in data

    def test_get_nonexistent_returns_404(self, api_client):
        response = api_client.get(DETAIL_URL.format(9999))
        assert response.status_code == 404


@pytest.mark.django_db
class TestUpdateHardwareProfile:
    def test_put_updates_all_fields_returns_200(self, api_client, make_profile):
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.put(
                DETAIL_URL.format(profile.pk),
                {"name": "2cpu-4gb", "vcpus": 2, "ram_value": 4, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "2cpu-4gb"
        assert data["vcpus"] == 2
        assert data["ram_display"] == "4 GB"
        assert "id" in data
        assert "created_at" in data

    def test_put_persists_changes(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            api_client.put(
                DETAIL_URL.format(profile.pk),
                {"name": "4cpu-4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"},
                format="json",
            )
        updated = HardwareProfile.objects.get(pk=profile.pk)
        assert updated.name == "4cpu-4gb"
        assert updated.vcpus == 4
        assert updated.ram_mb == 4096

    def test_patch_only_vcpus_keeps_other_fields(self, api_client, make_profile):
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"vcpus": 4},
                format="json",
            )
        assert response.status_code == 200
        data = response.json()
        assert data["vcpus"] == 4
        assert data["name"] == "2cpu-2gb"
        assert data["ram_display"] == "2 GB"

    def test_patch_only_name_keeps_vcpus_and_ram(self, api_client, make_profile):
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"name": "renamed-profile"},
                format="json",
            )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "renamed-profile"
        assert data["vcpus"] == 2
        assert data["ram_display"] == "2 GB"

    def test_patch_ram_updates_correctly(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="2cpu-2gb", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"ram_value": 512, "ram_unit": "MB"},
                format="json",
            )
        assert response.status_code == 200
        updated = HardwareProfile.objects.get(pk=profile.pk)
        assert updated.ram_mb == 512

    def test_put_nonexistent_returns_404(self, api_client):
        with patch(PATCH_HW, return_value=mock_host()):
            response = api_client.put(
                DETAIL_URL.format(9999),
                {"name": "ghost", "vcpus": 1, "ram_value": 512, "ram_unit": "MB"},
                format="json",
            )
        assert response.status_code == 404

    def test_patch_empty_payload_returns_200_noop(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host()):
            response = api_client.patch(DETAIL_URL.format(profile.pk), {}, format="json")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "my-profile"
        assert data["vcpus"] == 2
        assert data["ram_display"] == "2 GB"
        profile.refresh_from_db()
        assert profile.name == "my-profile"
        assert profile.vcpus == 2
        assert profile.ram_mb == 2048


@pytest.mark.django_db
class TestUpdateHardwareProfileValidation:
    def test_put_duplicate_name_other_profile_returns_400(self, api_client, make_profile):
        make_profile(name="existing-profile", vcpus=2, ram_mb=2048)
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host()):
            response = api_client.put(
                DETAIL_URL.format(profile.pk),
                {"name": "existing-profile", "vcpus": 2, "ram_value": 2, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 400
        assert "name" in response.json()

    def test_patch_same_name_as_self_returns_200(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host()):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"name": "my-profile"},
                format="json",
            )
        assert response.status_code == 200

    def test_put_invalid_name_uppercase_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        response = api_client.put(
            DETAIL_URL.format(profile.pk),
            {"name": "MyProfile", "vcpus": 2, "ram_value": 2, "ram_unit": "GB"},
            format="json",
        )
        assert response.status_code == 400
        assert "name" in response.json()

    def test_put_invalid_name_with_space_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        response = api_client.put(
            DETAIL_URL.format(profile.pk),
            {"name": "my profile", "vcpus": 2, "ram_value": 2, "ram_unit": "GB"},
            format="json",
        )
        assert response.status_code == 400
        assert "name" in response.json()

    def test_put_invalid_name_starts_with_hyphen_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        response = api_client.put(
            DETAIL_URL.format(profile.pk),
            {"name": "-myprofile", "vcpus": 2, "ram_value": 2, "ram_unit": "GB"},
            format="json",
        )
        assert response.status_code == 400
        assert "name" in response.json()

    def test_put_vcpus_zero_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        response = api_client.put(
            DETAIL_URL.format(profile.pk),
            {"name": "my-profile", "vcpus": 0, "ram_value": 2, "ram_unit": "GB"},
            format="json",
        )
        assert response.status_code == 400
        assert "vcpus" in response.json()

    def test_put_vcpus_negative_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        response = api_client.put(
            DETAIL_URL.format(profile.pk),
            {"name": "my-profile", "vcpus": -1, "ram_value": 2, "ram_unit": "GB"},
            format="json",
        )
        assert response.status_code == 400
        assert "vcpus" in response.json()

    def test_patch_vcpus_exceeds_host_returns_400_with_message(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"vcpus": 9999},
                format="json",
            )
        assert response.status_code == 400
        assert "vcpus" in response.json()
        assert "4" in str(response.json()["vcpus"])
        profile.refresh_from_db()
        assert profile.vcpus == 2

    def test_patch_ram_exceeds_host_returns_400_with_message(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"ram_value": 99999, "ram_unit": "MB"},
                format="json",
            )
        assert response.status_code == 400
        assert "ram_value" in response.json()
        assert "7373" in str(response.json()["ram_value"])
        profile.refresh_from_db()
        assert profile.ram_mb == 2048

    def test_put_hardware_detection_fails_returns_503(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, side_effect=HardwareDetectionError()):
            response = api_client.put(
                DETAIL_URL.format(profile.pk),
                {"name": "my-profile", "vcpus": 2, "ram_value": 2, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 503
        profile.refresh_from_db()
        assert profile.vcpus == 2

    def test_patch_ram_value_without_unit_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host()):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"ram_value": 4096},
                format="json",
            )
        assert response.status_code == 400

    def test_patch_ram_unit_without_value_returns_400(self, api_client, make_profile):
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        with patch(PATCH_HW, return_value=mock_host()):
            response = api_client.patch(
                DETAIL_URL.format(profile.pk),
                {"ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 400


@pytest.mark.django_db
class TestUpdatePreservesExecutionLogs:
    def test_editing_profile_does_not_affect_execution_logs(self, api_client, make_profile):
        from execucao_benchmark.models import ExecutionLog
        profile = make_profile(name="my-profile", vcpus=2, ram_mb=2048)
        log = ExecutionLog.objects.create(
            profile=profile,
            image="alpine:latest",
            container_id="abc123def456",
            exit_code=0,
            oom_killed=False,
            duration_seconds=1.5,
            logs="hello world",
        )
        with patch(PATCH_HW, return_value=mock_host(vcpus=4, ram_usable_mb=7373)):
            response = api_client.put(
                DETAIL_URL.format(profile.pk),
                {"name": "renamed-profile", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"},
                format="json",
            )
        assert response.status_code == 200
        log.refresh_from_db()
        assert log.profile_id == profile.pk
        assert log.image == "alpine:latest"
        assert log.exit_code == 0


@pytest.mark.django_db
class TestDeleteHardwareProfile:
    def test_delete_with_confirm_true_returns_204(self, api_client, make_profile):
        profile = make_profile(name="to-delete")
        response = api_client.delete(DETAIL_URL.format(profile.pk) + "?confirm=true")
        assert response.status_code == 204

    def test_delete_removes_profile_from_listing(self, api_client, make_profile):
        profile = make_profile(name="to-delete")
        api_client.delete(DETAIL_URL.format(profile.pk) + "?confirm=true")
        names = [p["name"] for p in api_client.get(URL).json()]
        assert "to-delete" not in names

    def test_delete_without_confirm_returns_400_and_keeps_profile(self, api_client, make_profile):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="keep-me")
        response = api_client.delete(DETAIL_URL.format(profile.pk))
        assert response.status_code == 400
        assert response.json() == {
            "detail": "Confirmação obrigatória: envie o parâmetro confirm=true para excluir este perfil."
        }
        assert HardwareProfile.objects.filter(pk=profile.pk).exists()

    @pytest.mark.parametrize("confirm_value", ["yes", "1", "false", "TRUE"])
    def test_delete_with_invalid_confirm_value_returns_400(self, api_client, make_profile, confirm_value):
        from hardware_profiles.models import HardwareProfile
        profile = make_profile(name="keep-me")
        response = api_client.delete(DETAIL_URL.format(profile.pk) + f"?confirm={confirm_value}")
        assert response.status_code == 400
        assert HardwareProfile.objects.filter(pk=profile.pk).exists()

    def test_delete_nonexistent_profile_returns_404(self, api_client):
        response = api_client.delete(DETAIL_URL.format(9999) + "?confirm=true")
        assert response.status_code == 404

    def test_delete_same_profile_twice_returns_404_on_second_call(self, api_client, make_profile):
        profile = make_profile(name="to-delete")
        first = api_client.delete(DETAIL_URL.format(profile.pk) + "?confirm=true")
        second = api_client.delete(DETAIL_URL.format(profile.pk) + "?confirm=true")
        assert first.status_code == 204
        assert second.status_code == 404

    def test_delete_logs_structured_success(self, api_client, make_profile):
        profile = make_profile(name="to-delete")
        with patch("hardware_profiles.views.logger") as mock_logger:
            api_client.delete(DETAIL_URL.format(profile.pk) + "?confirm=true")
        mock_logger.info.assert_any_call(
            "delete_profile",
            extra={
                "component": "hardware_profiles",
                "operation": "delete_profile",
                "profile_id": profile.pk,
                "profile_name": "to-delete",
                "confirm_provided": True,
                "result": "success",
            },
        )

    def test_delete_logs_structured_rejection(self, api_client, make_profile):
        profile = make_profile(name="keep-me")
        with patch("hardware_profiles.views.logger") as mock_logger:
            api_client.delete(DETAIL_URL.format(profile.pk))
        mock_logger.warning.assert_called_once()
        call_extra = mock_logger.warning.call_args[1]["extra"]
        assert call_extra["operation"] == "delete_profile"
        assert call_extra["result"] == "error"
        assert call_extra["reason"] == "confirmation_required"


@pytest.mark.django_db
class TestDeletePreservesExecutionLogs:
    def test_delete_preserves_execution_log_and_nulls_profile(self, api_client, make_profile):
        from execucao_benchmark.models import ExecutionLog

        profile = make_profile(name="used-profile")
        log = ExecutionLog.objects.create(
            profile=profile,
            image="alpine:latest",
            container_id="abc123def456",
            exit_code=0,
            oom_killed=False,
            duration_seconds=1.5,
            logs="hello world",
        )

        response = api_client.delete(DETAIL_URL.format(profile.pk) + "?confirm=true")

        assert response.status_code == 204
        log.refresh_from_db()
        assert log.profile_id is None
        assert log.image == "alpine:latest"
        assert log.container_id == "abc123def456"
        assert log.exit_code == 0
        assert log.duration_seconds == 1.5
        assert log.logs == "hello world"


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
