from django.db import models
from hardware_profiles.models import HardwareProfile


class ExecutionLog(models.Model):

    profile = models.ForeignKey(HardwareProfile, on_delete=models.SET_NULL, null=True, related_name="execution_logs")
    image = models.CharField(max_length=255)
    container_id = models.CharField(max_length=128)
    exit_code = models.IntegerField(null=True, blank=True)
    oom_killed = models.BooleanField(default=False)
    cgroup_memory_limit_bytes = models.BigIntegerField(
        null=True, blank=True, help_text="Limite lido diretamente do cgroup, pra prova de que foi imposto."
    )
    duration_seconds = models.FloatField(null=True, blank=True)
    logs = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        status = "OOM" if self.oom_killed else "OK"
        return f"{self.container_id[:12]} [{status}] - {self.image}"
