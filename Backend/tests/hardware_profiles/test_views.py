import pytest
from django.urls import reverse

URL = "/api/v1/hardware-profiles/"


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
