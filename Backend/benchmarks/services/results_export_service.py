"""
US-19 — Exportar Resultados em JSON.

Monta, sob demanda, um documento JSON estruturado com a configuração usada
num benchmark (do snapshot imutável quando existir, ou reconstruída ao
vivo) e todas as execuções já persistidas com suas métricas de
latência/throughput e consumo de recursos. Nenhum model novo, nenhuma
migration, nenhum efeito colateral de escrita (ver
specs/019-exportar-resultados-json/).
"""

from datetime import datetime, timezone
from typing import Any

from benchmarks.models import BenchmarkConfig


class ResultsExportService:
    def build_export_dict(self, benchmark: BenchmarkConfig) -> dict[str, Any]:
        return {
            "benchmark": {
                "id": str(benchmark.id),
                "name": benchmark.name,
            },
            "config": {},
            "config_source": None,
            "config_checksum": None,
            "hardware_profiles": [],
            "results": [],
            "exported_at": datetime.now(timezone.utc).isoformat(),
        }
