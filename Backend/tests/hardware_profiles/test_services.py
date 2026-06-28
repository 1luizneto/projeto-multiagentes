from unittest.mock import MagicMock, patch

import pytest

from hardware_profiles.services import (
    OS_RESERVE_MIN_MB,
    OS_RESERVE_PERCENT,
    HardwareDetectionError,
    get_host_hardware,
)


def _mock_vm(total_mb):
    vm = MagicMock()
    vm.total = total_mb * 1024 * 1024
    return vm


class TestGetHostHardware:
    def test_returns_vcpus(self):
        with patch("hardware_profiles.services.psutil.cpu_count", return_value=4):
            with patch(
                "hardware_profiles.services.psutil.virtual_memory",
                return_value=_mock_vm(8192),
            ):
                result = get_host_hardware()
        assert result["vcpus"] == 4

    def test_returns_ram_total_mb(self):
        with patch("hardware_profiles.services.psutil.cpu_count", return_value=4):
            with patch(
                "hardware_profiles.services.psutil.virtual_memory",
                return_value=_mock_vm(8192),
            ):
                result = get_host_hardware()
        assert result["ram_total_mb"] == 8192

    def test_reserve_large_host(self):
        # 8192 MB → 10% = 819 MB > 512 MB
        with patch("hardware_profiles.services.psutil.cpu_count", return_value=4):
            with patch(
                "hardware_profiles.services.psutil.virtual_memory",
                return_value=_mock_vm(8192),
            ):
                result = get_host_hardware()
        assert result["ram_reserve_mb"] == 819
        assert result["ram_usable_mb"] == 8192 - 819

    def test_reserve_small_host_uses_minimum(self):
        # 2048 MB → 10% = 204 MB < 512 MB → usar mínimo 512
        with patch("hardware_profiles.services.psutil.cpu_count", return_value=2):
            with patch(
                "hardware_profiles.services.psutil.virtual_memory",
                return_value=_mock_vm(2048),
            ):
                result = get_host_hardware()
        assert result["ram_reserve_mb"] == OS_RESERVE_MIN_MB
        assert result["ram_usable_mb"] == 2048 - OS_RESERVE_MIN_MB

    def test_reserve_boundary_exactly_10_percent_equals_minimum(self):
        # 5120 MB → 10% = 512 MB == mínimo 512 → reserva = 512
        with patch("hardware_profiles.services.psutil.cpu_count", return_value=4):
            with patch(
                "hardware_profiles.services.psutil.virtual_memory",
                return_value=_mock_vm(5120),
            ):
                result = get_host_hardware()
        assert result["ram_reserve_mb"] == 512
        assert result["ram_usable_mb"] == 5120 - 512

    def test_constants_values(self):
        assert OS_RESERVE_PERCENT == 0.10
        assert OS_RESERVE_MIN_MB == 512

    def test_psutil_failure_raises_hardware_detection_error(self):
        with patch(
            "hardware_profiles.services.psutil.cpu_count",
            side_effect=OSError("permission denied"),
        ):
            with pytest.raises(HardwareDetectionError):
                get_host_hardware()

    def test_psutil_virtual_memory_failure_raises_hardware_detection_error(self):
        with patch("hardware_profiles.services.psutil.cpu_count", return_value=4):
            with patch(
                "hardware_profiles.services.psutil.virtual_memory",
                side_effect=RuntimeError("cannot read memory"),
            ):
                with pytest.raises(HardwareDetectionError):
                    get_host_hardware()
