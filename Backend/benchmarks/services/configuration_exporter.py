import json
import yaml
from django.core.exceptions import ValidationError

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkConfiguration,
    FileFormat,
    MultimodalPrompt,
)


class ConfigurationExporter:
    @staticmethod
    def build_config_dict(benchmark: BenchmarkConfig) -> dict:
        models_data = [
            {
                "name": model.name,
                "tag": model.tag,
                "exact_version": model.exact_version,
            }
            for model in benchmark.slm_models.all()
        ]

        prompts_data = []
        for prompt in benchmark.prompts.all():
            base_data = {
                "label": prompt.label,
                "text": prompt.text,
                "expected_response": prompt.expected_response,
            }
            if hasattr(prompt, "multimodalprompt"):
                mp: MultimodalPrompt = prompt.multimodalprompt
                base_data.update({
                    "type": "MULTIMODAL",
                    "image_base64": mp.image_base64,
                    "image_format": mp.image_format,
                    "can_be_skipped": mp.can_be_skipped,
                })
            else:
                base_data["type"] = "TEXT"
            prompts_data.append(base_data)

        params = benchmark.generation_parameters

        return {
            "version": "1.0.0",
            "benchmark_name": benchmark.name,
            "description": benchmark.description,
            "number_of_executions": benchmark.number_of_executions,
            "generation_parameters": {
                "temperature": params.temperature,
                "seed": params.seed,
                "num_predict": params.num_predict,
                "num_ctx": params.num_ctx,
                "repeat_penalty": params.repeat_penalty,
                "top_k": params.top_k,
                "top_p": params.top_p,
            },
            "models": models_data,
            "prompts": prompts_data,
        }

    @classmethod
    def export_to_json(cls, benchmark: BenchmarkConfig) -> str:
        data = cls.build_config_dict(benchmark)
        return json.dumps(data, indent=2, ensure_ascii=False)

    @classmethod
    def export_to_yaml(cls, benchmark: BenchmarkConfig) -> str:
        data = cls.build_config_dict(benchmark)
        return yaml.dump(data, allow_unicode=True, sort_keys=False)

    @classmethod
    def generate_snapshot(
        cls,
        benchmark: BenchmarkConfig,
        file_format: FileFormat = FileFormat.JSON,
    ) -> BenchmarkConfiguration:
        config_dict = cls.build_config_dict(benchmark)

        safe_name = benchmark.name.lower().replace(" ", "_")
        identifier = f"snap_{safe_name}_{benchmark.id.hex[:8]}"

        snapshot = BenchmarkConfiguration.objects.create(
            identifier=identifier,
            full_config=config_dict,
            file_format=file_format,
            description=(
                "Snapshot gerado automaticamente para o benchmark"
                f" '{benchmark.name}'."
            ),
            version="1.0.0",
        )

        benchmark.snapshot = snapshot
        benchmark.save()

        return snapshot