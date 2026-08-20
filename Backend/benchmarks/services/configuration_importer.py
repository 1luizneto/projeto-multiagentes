import json
import yaml
from django.core.exceptions import ValidationError
from django.db import transaction

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkConfiguration,
    FileFormat,
    GenerationParameters,
    ImageFormat,
    MultimodalPrompt,
    TextPrompt,
)
from benchmarks.services.model_factory import ModelFactory


class ConfigurationImporter:
    def __init__(self, model_factory: ModelFactory | None = None):
        self.model_factory = model_factory or ModelFactory()

    def import_from_json(self, raw_json: str) -> BenchmarkConfig:
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            raise ValidationError({
                "arquivo": "O conteúdo fornecido não é um JSON válido."
            })
        return self._process_import(data, FileFormat.JSON)

    def import_from_yaml(self, raw_yaml: str) -> BenchmarkConfig:
        try:
            data = yaml.safe_load(raw_yaml)
            if not isinstance(data, dict):
                raise ValueError()
        except Exception:
            raise ValidationError({
                "arquivo": (
                    "O conteúdo fornecido não é um YAML estruturado válido."
                )
            })
        return self._process_import(data, FileFormat.YAML)

    @transaction.atomic
    def _process_import(
        self, data: dict, source_format: FileFormat
    ) -> BenchmarkConfig:
        self._validate_schema(data)

        models_list = []
        for m_data in data["models"]:
            name_tag = f"{m_data['name']}:{m_data.get('tag', 'latest')}"
            model_instance = self.model_factory.create_ollama_model(name_tag)

            exact_v = m_data.get("exact_version")
            if exact_v and model_instance.exact_version != exact_v:
                raise ValidationError({
                    "reprodutibilidade": (
                        "Violacão da US-09: Divergência de hash SHA-256 no"
                        f" modelo '{name_tag}'. Esperado no snapshot:"
                        f" {exact_v} | Instalado localmente:"
                        f" {model_instance.exact_version}."
                    )
                })
            models_list.append(model_instance)

        p_data = data["generation_parameters"]
        gen_params = GenerationParameters.objects.create(
            temperature=p_data.get("temperature", 0.0),
            seed=p_data.get("seed"),
            num_predict=p_data.get("num_predict"),
            num_ctx=p_data.get("num_ctx", 2048),
            repeat_penalty=p_data.get("repeat_penalty", 1.1),
            top_k=p_data.get("top_k", 40),
            top_p=p_data.get("top_p", 0.9),
            fixed_for_all=True,
        )

        benchmark = BenchmarkConfig.objects.create(
            name=data["benchmark_name"],
            description=data.get("description", ""),
            number_of_executions=data.get("number_of_executions", 20),
            generation_parameters=gen_params,
        )
        benchmark.slm_models.set(models_list)

        # 006c (US2): prompts importados também nascem na biblioteca
        # primeiro (mesma regra de BenchmarkSerializer.create(), FR-008),
        # depois clonados pro benchmark importado.
        for pr_data in data["prompts"]:
            prompt_type = pr_data.get("type", "TEXT").upper()

            if prompt_type == "MULTIMODAL":
                raw_base64 = pr_data.get("image_base64", "")
                library_prompt = MultimodalPrompt.objects.create(
                    label=pr_data["label"],
                    text=pr_data["text"],
                    expected_response=pr_data.get("expected_response"),
                    image_base64=raw_base64,
                    image_format=pr_data.get("image_format", ImageFormat.PNG),
                    image_size=len(raw_base64),
                    can_be_skipped=pr_data.get("can_be_skipped", False),
                )
            else:
                library_prompt = TextPrompt.objects.create(
                    label=pr_data["label"],
                    text=pr_data["text"],
                    expected_response=pr_data.get("expected_response"),
                )

            library_prompt.clone_for_benchmark(benchmark)

        safe_name = benchmark.name.lower().replace(" ", "_")
        identifier = f"imported_{safe_name}_{benchmark.id.hex[:8]}"
        snapshot = BenchmarkConfiguration.objects.create(
            identifier=identifier,
            full_config=data,
            file_format=source_format,
            description=(
                f"Snapshot importado do manifesto '{data['benchmark_name']}'."
            ),
            version=data.get("version", "1.0.0"),
        )

        benchmark.snapshot = snapshot
        benchmark.save()

        return benchmark

    @staticmethod
    def _validate_schema(data: dict) -> None:
        required_keys = {
            "benchmark_name",
            "models",
            "generation_parameters",
            "prompts",
        }
        missing = required_keys - set(data.keys())
        if missing:
            raise ValidationError({
                "manifesto": (
                    "Estrutura inválida. Chaves obrigatórias ausentes:"
                    f" {missing}"
                )
            })
        if (
            not isinstance(data.get("models"), list)
            or len(data["models"]) == 0
        ):
            raise ValidationError({
                "models": (
                    "O manifesto deve declarar uma lista contendo ao menos 1"
                    " modelo."
                )
            })
        if (
            not isinstance(data.get("prompts"), list)
            or len(data["prompts"]) == 0
        ):
            raise ValidationError({
                "prompts": (
                    "O manifesto deve declarar uma lista contendo ao menos 1"
                    " prompt."
                )
            })