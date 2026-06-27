import psutil
from rest_framework.exceptions import APIException
from rest_framework import status


class HardwareDetectionError(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Não foi possível detectar o hardware do host. Verifique as permissões do sistema."
    default_code = "hardware_detection_error"


OS_RESERVE_PERCENT = 0.10
OS_RESERVE_MIN_MB = 512


def get_host_hardware():
    try:
        vcpus = psutil.cpu_count(logical=True)
        ram_total_mb = psutil.virtual_memory().total // (1024 * 1024)
    except Exception as exc:
        raise HardwareDetectionError() from exc

    ram_reserve_mb = max(int(ram_total_mb * OS_RESERVE_PERCENT), OS_RESERVE_MIN_MB)
    ram_usable_mb = ram_total_mb - ram_reserve_mb

    return {
        "vcpus": vcpus,
        "ram_total_mb": ram_total_mb,
        "ram_reserve_mb": ram_reserve_mb,
        "ram_usable_mb": ram_usable_mb,
    }
