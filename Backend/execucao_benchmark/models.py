from django.db import models

# Create your models here.
from django.db import models

class HardwareProfile(models.Model):
    name = models.CharField(max_length=100);
    cpus = models.FloatField(help_text="Equivalente de cpus, por ex: 0.5, 1, 2")
    memory_mb = models.PositiveBigIntegerField(help_text='Memoria em MB')
    allow_swap = models.BooleanField(default=False, 
                                     help_text='não mermite um OOM (chamado out of memory), caso o modelo nao suporte o nivem baixo de memoria')
    
    def __str__(self) -> str:
        return f'nome: {self.name}, cpus: {self.cpus}, memoria: {self.memory_mb}'



class ExecutionLog(models.Model):

    profile = models.ForeignKey(HardwareProfile, on_delete=models.CASCADE, related_name="logs")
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
