import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

from hardware_profiles.models import HardwareProfile
from hardware_profiles.services import HardwareDetectionError


# ===== Fixtures =====

@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def mock_hardware(mocker):
    mock = mocker.patch("hardware_profiles.services.get_host_hardware")
    mock.return_value = {
        "vcpus": 4,
        "ram_total_mb": 8192,
        "ram_reserve_mb": 819,
        "ram_usable_mb": 7373,
    }
    return mock


@pytest.fixture
def mock_hardware_2vcpus(mocker):
    mock = mocker.patch("hardware_profiles.services.get_host_hardware")
    mock.return_value = {
        "vcpus": 2,
        "ram_total_mb": 4096,
        "ram_reserve_mb": 512,
        "ram_usable_mb": 3584,
    }
    return mock


@pytest.fixture
def create_profile(db):
    def _create(name, vcpus=2, ram_mb=2048):
        return HardwareProfile.objects.create(name=name, vcpus=vcpus, ram_mb=ram_mb)
    return _create


# ===== Testes =====

# TC-001: Criação bem-sucedida
@pytest.mark.django_db
def test_create_profile_success(api_client, mock_hardware):
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "2cpu-2gb",
        "vcpus": 2,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["name"] == "2cpu-2gb"
    assert response.data["vcpus"] == 2
    assert response.data["ram_display"] == "2 GB"  # valida a exibição

    # Verifica no banco
    profile = HardwareProfile.objects.get(name="2cpu-2gb")
    assert profile.ram_mb == 2048


# TC-002: Nome duplicado
@pytest.mark.django_db
def test_create_profile_duplicate_name(api_client, mock_hardware, create_profile):
    create_profile("2cpu-2gb")
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "2cpu-2gb",
        "vcpus": 2,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in response.data
    assert "Já existe" in str(response.data["name"])


# TC-003: Formato inválido
@pytest.mark.django_db
def test_create_profile_invalid_name_format(api_client, mock_hardware):
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "Nome Invalido",
        "vcpus": 2,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in response.data
    assert "apenas letras minúsculas" in str(response.data["name"])


# TC-004: vCPUs negativo
@pytest.mark.django_db
def test_create_profile_negative_vcpus(api_client, mock_hardware):
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "negative-cpu",
        "vcpus": -1,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    # O campo vcpus é validado no serializer (validate_vcpus)
    assert "vcpus" in response.data
    


# TC-005: Excede vCPUs do host
@pytest.mark.django_db
def test_create_profile_exceeds_vcpus(api_client, mock_hardware):
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "too-many-cpus",
        "vcpus": 5,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "vcpus" in response.data
    assert "Excede a capacidade do host" in response.data["vcpus"][0]
    assert "Disponível: 4" in response.data["vcpus"][0]


# TC-006: Excede RAM utilizável
@pytest.mark.django_db
def test_create_profile_exceeds_ram(api_client, mock_hardware):
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "too-much-ram",
        "vcpus": 2,
        "ram_value": 8,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "ram_value" in response.data
    assert "Excede a RAM utilizável" in response.data["ram_value"][0]
    assert "Disponível: 7373" in response.data["ram_value"][0]


# TC-007: Criação com hardware diferente (2 vCPUs, 4GB total)
@pytest.mark.django_db
def test_create_profile_with_different_hardware(api_client, mock_hardware_2vcpus):
    url = reverse("hardware-profile-list-create")
    # RAM utilizável = 3584 MB, então 3 GB (3072 MB) cabe, 4 GB (4096) não
    data = {
        "name": "small-profile",
        "vcpus": 2,
        "ram_value": 3,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    profile = HardwareProfile.objects.get(name="small-profile")
    assert profile.ram_mb == 3072
    assert response.data["ram_display"] == "3 GB"


# TC-008: Listagem ordenada
@pytest.mark.django_db
def test_list_profiles_ordered(api_client, mock_hardware, create_profile):
    create_profile("zebra", 1, 512)
    create_profile("alpha", 2, 1024)
    create_profile("beta", 1, 512)

    url = reverse("hardware-profile-list-create")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    names = [p["name"] for p in response.data]
    assert names == ["alpha", "beta", "zebra"]


# TC-009: Edição (PUT) bem-sucedida
@pytest.mark.django_db
def test_update_profile_success(api_client, mock_hardware, create_profile):
    profile = create_profile("2cpu-2gb", 2, 2048)
    url = reverse("hardware-profile-detail", kwargs={"pk": profile.pk})
    data = {
        "name": "4cpu-4gb",
        "vcpus": 4,
        "ram_value": 4,
        "ram_unit": "GB"
    }
    response = api_client.put(url, data, format="json")

    assert response.status_code == status.HTTP_200_OK
    profile.refresh_from_db()
    assert profile.name == "4cpu-4gb"
    assert profile.vcpus == 4
    assert profile.ram_mb == 4096
    assert response.data["ram_display"] == "4 GB"


# TC-010: Edição excede vCPUs
@pytest.mark.django_db
def test_update_profile_exceeds_vcpus(api_client, mock_hardware, create_profile):
    profile = create_profile("2cpu-2gb", 2, 2048)
    url = reverse("hardware-profile-detail", kwargs={"pk": profile.pk})
    data = {
        "name": "too-many",
        "vcpus": 5,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.put(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "vcpus" in response.data
    assert "Excede a capacidade" in response.data["vcpus"][0]


# TC-011: Edição com nome duplicado
@pytest.mark.django_db
def test_update_profile_duplicate_name(api_client, mock_hardware, create_profile):
    profile1 = create_profile("alpha", 2, 2048)
    profile2 = create_profile("beta", 2, 2048)
    url = reverse("hardware-profile-detail", kwargs={"pk": profile2.pk})
    data = {
        "name": "alpha",
        "vcpus": 2,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.put(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "name" in response.data
    assert "Já existe" in str(response.data["name"])


# TC-012: Exclusão com confirmação
@pytest.mark.django_db
def test_delete_profile_with_confirmation(api_client, mock_hardware, create_profile):
    profile = create_profile("to-delete", 2, 2048)
    url = reverse("hardware-profile-detail", kwargs={"pk": profile.pk})
    response = api_client.delete(f"{url}?confirm=true")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert HardwareProfile.objects.count() == 0


# TC-013: Exclusão sem confirmação
@pytest.mark.django_db
def test_delete_profile_without_confirmation(api_client, mock_hardware, create_profile):
    profile = create_profile("protected", 2, 2048)
    url = reverse("hardware-profile-detail", kwargs={"pk": profile.pk})
    # Sem parâmetro
    response = api_client.delete(url)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "confirm=true" in response.data["detail"]

    # Com parâmetro inválido
    response = api_client.delete(f"{url}?confirm=no")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "confirm=true" in response.data["detail"]

    assert HardwareProfile.objects.count() == 1


# TC-014: Exclusão preserva ExecutionLog (esboço)
@pytest.mark.django_db
def test_delete_profile_preserves_execution_logs(api_client, mock_hardware, create_profile):
    profile = create_profile("with-logs", 2, 2048)
    url = reverse("hardware-profile-detail", kwargs={"pk": profile.pk})
    response = api_client.delete(f"{url}?confirm=true")
    assert response.status_code == status.HTTP_204_NO_CONTENT
    # Futuramente: verificar que logs associados permanecem com profile null


# TC-015: Host info
@pytest.mark.django_db
def test_host_info_success(api_client, mock_hardware):
    url = reverse("host-info")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["vcpus"] == 4
    assert response.data["ram_total_mb"] == 8192
    assert response.data["ram_reserve_mb"] == 819
    assert response.data["ram_usable_mb"] == 7373


# TC-016: Falha na detecção de hardware
@pytest.mark.django_db
def test_create_profile_hardware_detection_fails(api_client, mocker):
    mocker.patch(
        "hardware_profiles.views.get_host_hardware",
        side_effect=HardwareDetectionError()
    )
    url = reverse("hardware-profile-list-create")
    data = {
        "name": "fail-profile",
        "vcpus": 2,
        "ram_value": 2,
        "ram_unit": "GB"
    }
    response = api_client.post(url, data, format="json")

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert "Não foi possível detectar o hardware" in response.data["detail"]