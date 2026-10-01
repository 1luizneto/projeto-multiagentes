import logging
import uuid

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from benchmarks.models import BenchmarkConfig
from benchmarks.serializers import BenchmarkSerializer
from benchmarks.services import (
    BenchmarkComparisonService,
    BenchmarkExecutor,
    ComparativeMatrixService,
    ConfigBaseMismatchError,
    ConfigurationValidator,
    QualityJudgeService,
    ReproducibilityService,
    ResultsExportService,
    RunNotAvailableError,
)

logger = logging.getLogger(__name__)


def _is_valid_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False

CREATE_VALIDATION_ERROR_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description=(
        "Dados inválidos: modelos/perfis fora dos limites permitidos, prompts ausentes, "
        "ou parâmetros de geração inválidos."
    ),
    examples=[
        OpenApiExample(
            "Nenhum perfil de hardware associado (US-10)",
            value={"hardware_profiles": ["O benchmark deve possuir entre 1 e 5 perfis de hardware associados."]},
        ),
        OpenApiExample(
            "Mais perfis do que o limite configurado (US-10)",
            value={"hardware_profiles": ["O benchmark deve possuir entre 1 e 5 perfis de hardware associados."]},
        ),
        OpenApiExample(
            "Fora do limite de modelos (US-05)",
            value={"slm_models": ["O benchmark deve possuir entre 1 e 3 modelos alocados."]},
        ),
    ],
)

MISSING_PROFILE_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="Nenhum perfil de hardware associado ao benchmark — a execução não é iniciada.",
    examples=[
        OpenApiExample(
            "Perfil obrigatório",
            value={"error": "É necessário associar ao menos um perfil de hardware antes de iniciar a execução."},
        )
    ],
)

DOCKER_UNAVAILABLE_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description=(
        "O Docker não está disponível no host no momento da execução — necessário para restringir "
        "CPU/RAM por perfil (US-10/US-11). Nenhuma célula chega a ser criada/disparada."
    ),
    examples=[
        OpenApiExample(
            "Docker indisponível",
            value={"error": "Ambiente de restrição de hardware (Docker) indisponível — não é possível iniciar a execução."},
        )
    ],
)

ALREADY_RUNNING_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="O benchmark já está em execução.",
    examples=[
        OpenApiExample("Já em execução", value={"error": "Este benchmark já se encontra em execução."})
    ],
)

EXECUTION_FAILURE_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="Falha inesperada durante a execução (ex.: erro não tratado no orquestrador).",
    examples=[OpenApiExample("Falha inesperada", value={"error": "Falha na execução: <detalhe>"})],
)


class BenchmarkViewSet(viewsets.ModelViewSet):
    queryset = BenchmarkConfig.objects.all()
    serializer_class = BenchmarkSerializer

    @extend_schema(
        tags=["Benchmarks"],
        summary="Criar configuração de benchmark",
        description=(
            "Cria uma configuração de benchmark: modelos SLM (1-3, US-05), perfis de hardware "
            "(1-5, configurável via `MAX_HARDWARE_PROFILES_PER_BENCHMARK`, US-10), prompts, "
            "parâmetros de geração e número de execuções (N). Os perfis de hardware são "
            "obrigatórios — sem eles a execução (`/executar/`) não pode ser iniciada."
        ),
        responses={201: BenchmarkSerializer, 400: CREATE_VALIDATION_ERROR_RESPONSE},
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()

        val_result = ConfigurationValidator.validate_full_benchmark(instance)

        headers = self.get_success_headers(serializer.data)
        response_data = serializer.data
        response_data["validation_warnings"] = val_result.get("warnings", [])

        return Response(
            response_data, status=status.HTTP_201_CREATED, headers=headers
        )

    @extend_schema(
        tags=["Benchmarks"],
        summary="Iniciar execução do benchmark (US-10)",
        description=(
            "Monta a matriz modelo × perfil de hardware × prompt × N e dispara cada inferência via "
            "API Ollama dentro de um container restrito ao perfil da célula (CPU/RAM aplicados via "
            "Docker, US-11). Quando há perfil(is) de hardware associado(s) — sempre, já que é "
            "obrigatório — a execução roda **estritamente sequencial**: o parâmetro `strategy` é "
            "aceito por compatibilidade mas é ignorado, nunca dois containers restritos rodam ao "
            "mesmo tempo no host. Falha por limite de memória (OOM) não é retentada — a célula é "
            "marcada como falha e a execução segue para as demais."
        ),
        request={
            "application/json": {
                "type": "object",
                "properties": {
                    "strategy": {
                        "type": "string",
                        "enum": ["SEQUENTIAL", "PARALLEL_2", "PARALLEL_4", "PARALLEL_MAX"],
                        "description": "Aceito por compatibilidade, mas ignorado — a execução com perfis de hardware é sempre sequencial.",
                    }
                },
            }
        },
        responses={
            200: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Execução concluída (ou interrompida) — mesmo formato do endpoint `/progresso/`.",
            ),
            400: MISSING_PROFILE_RESPONSE,
            409: ALREADY_RUNNING_RESPONSE,
            500: EXECUTION_FAILURE_RESPONSE,
            503: DOCKER_UNAVAILABLE_RESPONSE,
        },
    )
    @action(detail=True, methods=["post"], url_path="executar")
    def execute(self, request, pk=None):
        benchmark = self.get_object()
        strategy = request.data.get("strategy", "SEQUENTIAL")

        executor = BenchmarkExecutor()
        try:
            progress_data = executor.execute_all(benchmark, strategy=strategy)
            return Response(progress_data, status=status.HTTP_200_OK)
        except RuntimeError as e:
            message = str(e)
            if "perfil de hardware" in message:
                return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)
            if "indisponível" in message:
                return Response(
                    {"error": message}, status=status.HTTP_503_SERVICE_UNAVAILABLE
                )
            return Response({"error": message}, status=status.HTTP_409_CONFLICT)
        except Exception as e:
            return Response(
                {"error": f"Falha na execução: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @extend_schema(
        tags=["Benchmarks"],
        summary="Consultar progresso da execução (US-10)",
        description=(
            "Retorna células concluídas/total, refletindo a matriz completa modelo × perfil × "
            "prompt × N (o total real inclui a dimensão de perfis de hardware)."
        ),
        responses={200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Progresso atual do benchmark.")},
    )
    @action(detail=True, methods=["get"], url_path="progresso")
    def progress(self, request, pk=None):
        benchmark = self.get_object()
        data = BenchmarkExecutor().get_progress(benchmark)
        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Consultar resultados agregados do benchmark",
        description=(
            "Retorna estatísticas agregadas do benchmark: contagens gerais (`analytics`) e, "
            "por célula (modelo x perfil de hardware x prompt), mediana/IQR/p95 de latência "
            "e throughput (`cells`) — US-20a. Para os resultados individuais (uma linha por "
            "execução/repetição), use `GET /execucoes/?benchmark=<id>`."
        ),
        responses={200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Estatísticas agregadas do benchmark.")},
    )
    @action(detail=True, methods=["get"], url_path="resultados")
    def results(self, request, pk=None):
        benchmark = self.get_object()
        data = BenchmarkExecutor().generate_results(benchmark)
        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Matriz comparativa e fronteira de Pareto (US-20c)",
        description=(
            "Retorna a matriz comparativa do benchmark: uma célula por combinação modelo x "
            "perfil de hardware (agregando todos os prompts/repetições dessa combinação), com "
            "latência (mediana), qualidade (nota média, US-22) e recurso (RAM pico) — e sinaliza "
            "quais combinações são Pareto-ótimas (`pareto_optimal`). Escopo deliberadamente "
            "restrito a dados: nenhum gráfico/imagem é gerado aqui (fica com o frontend). Ver "
            "`specs/020c-matriz-comparativa-pareto/contracts/matriz-comparativa.md`."
        ),
        responses={200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Matriz comparativa do benchmark.")},
    )
    @action(detail=True, methods=["get"], url_path="matriz-comparativa")
    def comparative_matrix(self, request, pk=None):
        benchmark = self.get_object()
        data = ComparativeMatrixService().build_matrix(benchmark)
        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Verificação de reprodutibilidade entre duas rodadas (RNF-02)",
        description=(
            "Compara duas rodadas (`run_number`) do mesmo benchmark. Primeiro valida se as "
            "duas usaram a mesma configuração-base (modelos, perfis, prompts e parâmetros de "
            "geração/seed) — se não, recusa com 400 e `config_base_diff` (FR-013). Se sim, "
            "reporta a equivalência estatística de latência (Mann-Whitney U, mesmo critério "
            "de US-20b) e sinaliza, sem bloquear, divergências de versão Docker/Ollama. "
            "Sem `run_a`/`run_b`, compara as duas rodadas mais recentes. Ver "
            "`specs/rnf01-02-desempenho-reprodutibilidade/contracts/reprodutibilidade.md`."
        ),
        parameters=[
            OpenApiParameter("run_a", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
            OpenApiParameter("run_b", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
        ],
        responses={
            200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Veredito de reprodutibilidade."),
            400: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Rodada inválida/indisponível, ou configuração-base divergente (FR-013).",
            ),
        },
    )
    @action(detail=True, methods=["get"], url_path="reprodutibilidade")
    def reproducibility(self, request, pk=None):
        benchmark = self.get_object()  # 404 quando não existe

        runs = {}
        for param in ("run_a", "run_b"):
            raw = request.query_params.get(param)
            if raw is None:
                runs[param] = None
                continue
            try:
                runs[param] = int(raw)
                if runs[param] < 1:
                    raise ValueError
            except ValueError:
                logger.warning(
                    "Verificação de reprodutibilidade rejeitada: parâmetro inválido",
                    extra={"benchmark_id": str(benchmark.id), "param": param, "value": raw},
                )
                return Response(
                    {"error": f"Parâmetro '{param}' deve ser um número de rodada inteiro positivo."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            data = ReproducibilityService().check(benchmark, runs["run_a"], runs["run_b"])
        except ConfigBaseMismatchError as e:
            # FR-013: recusa com o motivo detalhado.
            return Response(
                {"error": str(e), "config_base_diff": {"differences": e.differences}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except RunNotAvailableError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Exportar resultados completos em JSON (US-19)",
        description=(
            "Monta, sob demanda, um documento JSON estruturado com a configuração usada no "
            "benchmark (do snapshot imutável já persistido quando existir, ou reconstruída ao "
            "vivo — `config_source` indica qual das duas) e uma entrada por execução já "
            "registrada, com métricas de latência/throughput e consumo de recursos quando "
            "disponíveis. Operação somente-leitura: nunca cria um snapshot novo como efeito "
            "colateral. Funciona com o benchmark em qualquer estado — inclusive sem nenhuma "
            "execução ainda (`results: []`, não é erro). Ver "
            "`specs/019-exportar-resultados-json/contracts/exportar-resultados.md`."
        ),
        responses={
            200: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Documento de exportação completo — ver contracts/exportar-resultados.md.",
                examples=[
                    OpenApiExample(
                        "Benchmark com execuções",
                        value={
                            "benchmark": {
                                "id": "<uuid>", "name": "bench-perfil-2gb",
                                "description": "Benchmark de validação", "status": "COMPLETED",
                                "number_of_executions": 20,
                            },
                            "config": {"benchmark_name": "bench-perfil-2gb", "models": ["..."], "prompts": ["..."]},
                            "config_source": "snapshot",
                            "config_checksum": "3f2a9c...",
                            "hardware_profiles": [{"id": "1", "name": "2cpu-2gb", "vcpus": 2, "ram_mb": 2048}],
                            "results": [
                                {
                                    "execution_id": "<uuid>", "model_name": "llama3.2:1b",
                                    "prompt_label": "q1", "hardware_profile": {"id": "1", "name": "2cpu-2gb"},
                                    "attempt_number": 1, "status": "COMPLETED",
                                    "generated_response": "Paris.", "response_time": 1.42,
                                    "generated_tokens": 18, "is_cold_start": True, "error": None,
                                    "quality_evaluation": {"score": 0.9, "rationale": "Corresponde ao gabarito.", "judge_model": "gemini-2.5-flash", "evaluated_at": "2026-08-18T14:32:00Z"},
                                    "latency_metrics": {"tokens_per_second": 18.4, "ttft_ms": 230.5},
                                    "resource_metrics": {"peak_ram_mb": 1820.5, "avg_cpu_percent": 65.2},
                                }
                            ],
                            "exported_at": "2026-08-18T14:32:00Z",
                        },
                    ),
                ],
            ),
            404: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Benchmark inexistente.",
                examples=[OpenApiExample("Não encontrado", value={"error": "Benchmark '<uuid>' não encontrado."})],
            ),
        },
    )
    @action(detail=True, methods=["get"], url_path="exportar-resultados")
    def export_results(self, request, pk=None):
        # US-19 (T003): lookup explícito (não self.get_object()) pra poder
        # emitir o mesmo formato de erro/log de compare() (US-21) — ver
        # research.md "Nota (404)" e achado I1/I2 do /speckit-analyze.
        # _is_valid_uuid evita 500 (ValidationError) em pk malformado —
        # mesmo efeito prático que get_object_or_404 já daria via get_object().
        try:
            if not _is_valid_uuid(pk):
                raise BenchmarkConfig.DoesNotExist
            benchmark = BenchmarkConfig.objects.get(pk=pk)
        except BenchmarkConfig.DoesNotExist:
            logger.warning(
                "Exportação de resultados rejeitada: benchmark não encontrado",
                extra={"benchmark_id": pk},
            )
            return Response(
                {"error": f"Benchmark '{pk}' não encontrado."},
                status=status.HTTP_404_NOT_FOUND,
            )

        logger.info(
            "Exportação de resultados solicitada",
            extra={"benchmark_id": str(benchmark.id)},
        )

        data = ResultsExportService().build_export_dict(benchmark)
        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Comparar dois benchmarks distintos (US-21)",
        description=(
            "Compara dois benchmarks salvos: métricas de desempenho, consumo de recursos, "
            "qualidade de resposta (nota real do juiz de IA, US-22 — `avg_score` da avaliação "
            "corrente por execução) e tamanho em disco lado a lado, com "
            "indicação de qual lado foi mais favorável em cada métrica — e diferenças de "
            "configuração (modelos, perfis, N, parâmetros de geração, timeout) sinalizadas "
            "explicitamente. Métricas de recursos/qualidade indicam `available_a`/`available_b` "
            "quando um dos dois lados não tem o dado (nunca um valor zerado enganoso)."
        ),
        parameters=[
            OpenApiParameter(
                name="benchmark_a", type=OpenApiTypes.UUID, location=OpenApiParameter.QUERY,
                required=True, description="Id de um dos dois benchmarks a comparar.",
            ),
            OpenApiParameter(
                name="benchmark_b", type=OpenApiTypes.UUID, location=OpenApiParameter.QUERY,
                required=True, description="Id do outro benchmark a comparar.",
            ),
        ],
        responses={
            200: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Comparação completa — ver contracts/comparar-benchmarks.md.",
            ),
            400: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description=(
                    "Parâmetro ausente/inválido, mesmo benchmark nos dois lados, ou um dos"
                    " dois benchmarks sem execução concluída."
                ),
                examples=[
                    OpenApiExample(
                        "Mesmo benchmark nos dois lados",
                        value={"error": "Não é possível comparar um benchmark consigo mesmo."},
                    ),
                    OpenApiExample(
                        "Benchmark sem execução concluída",
                        value={"error": "O benchmark 'Meu Benchmark' (<uuid>) ainda não tem execuções concluídas para comparar."},
                    ),
                    OpenApiExample(
                        "Parâmetro ausente ou inválido",
                        value={"error": "Parâmetros 'benchmark_a' e 'benchmark_b' são obrigatórios e devem ser UUIDs válidos."},
                    ),
                ],
            ),
            404: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Um dos dois ids não corresponde a um benchmark existente.",
                examples=[OpenApiExample("Não encontrado", value={"error": "Benchmark '<uuid>' não encontrado."})],
            ),
        },
    )
    @action(detail=False, methods=["get"], url_path="comparar")
    def compare(self, request):
        # US-21 (T018, US3): benchmark_a/benchmark_b ausentes ou não-UUID
        # -> 400; id que não existe -> 404; mesmo benchmark ou sem execução
        # concluída (validado dentro do serviço) -> 400.
        benchmark_a_id = request.query_params.get("benchmark_a")
        benchmark_b_id = request.query_params.get("benchmark_b")

        for label, raw_id in (("benchmark_a", benchmark_a_id), ("benchmark_b", benchmark_b_id)):
            if not raw_id or not _is_valid_uuid(raw_id):
                logger.warning(
                    "Comparação de benchmarks rejeitada: parâmetro inválido/ausente",
                    extra={"param": label, "value": raw_id},
                )
                return Response(
                    {
                        "error": (
                            "Parâmetros 'benchmark_a' e 'benchmark_b' são"
                            " obrigatórios e devem ser UUIDs válidos."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            benchmark_a = BenchmarkConfig.objects.get(pk=benchmark_a_id)
            benchmark_b = BenchmarkConfig.objects.get(pk=benchmark_b_id)
        except BenchmarkConfig.DoesNotExist:
            missing_id = (
                benchmark_a_id
                if not BenchmarkConfig.objects.filter(pk=benchmark_a_id).exists()
                else benchmark_b_id
            )
            logger.warning(
                "Comparação de benchmarks rejeitada: benchmark não encontrado",
                extra={"benchmark_id": missing_id},
            )
            return Response(
                {"error": f"Benchmark '{missing_id}' não encontrado."},
                status=status.HTTP_404_NOT_FOUND,
            )

        logger.info(
            "Comparação de benchmarks solicitada",
            extra={
                "benchmark_a_id": str(benchmark_a.id),
                "benchmark_b_id": str(benchmark_b.id),
            },
        )

        try:
            data = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)
        except ValueError as e:
            logger.warning(
                "Comparação de benchmarks rejeitada",
                extra={
                    "benchmark_a_id": str(benchmark_a.id),
                    "benchmark_b_id": str(benchmark_b.id),
                    "error": str(e),
                },
            )
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Disparar avaliação de qualidade das respostas (US-22)",
        description=(
            "Dispara, via ação explícita e separada (nunca automática, nunca síncrona com a "
            "inferência cronometrada — RNF-01), a comparação de cada resposta gerada com o "
            "gabarito do prompt (`expected_response`) através de um juiz de IA (Gemini). Por "
            "padrão só processa execuções ainda sem nenhuma avaliação; `forcar_reavaliacao` "
            "reprocessa as já avaliadas, somando ao histórico (nunca sobrescreve, FR-008). "
            "Coberto pela exceção de LLM-as-judge do Princípio I da constituição (v1.1.0). Ver "
            "`specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md`."
        ),
        request={
            "application/json": {
                "type": "object",
                "properties": {
                    "forcar_reavaliacao": {
                        "type": "boolean",
                        "description": "Quando true, reavalia execuções que já têm avaliação (default false).",
                    }
                },
            }
        },
        responses={
            200: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Resultado da avaliação — ver contracts/avaliar-qualidade.md.",
                examples=[
                    OpenApiExample(
                        "Avaliação concluída",
                        value={
                            "benchmark_id": "<uuid>", "forced_reevaluation": False,
                            "evaluated": [{"execution_id": "<uuid>", "score": 0.9, "rationale": "Corresponde ao gabarito."}],
                            "kept": [], "missing_ground_truth": ["<uuid>"], "not_completed": [], "failures": [],
                        },
                    ),
                ],
            ),
            400: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="GEMINI_API_KEY não configurada no ambiente do backend (FR-005).",
                examples=[
                    OpenApiExample(
                        "Chave ausente",
                        value={"error": "Avaliação de qualidade indisponível: GEMINI_API_KEY não configurada no ambiente do backend."},
                    )
                ],
            ),
            404: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Benchmark inexistente.",
                examples=[OpenApiExample("Não encontrado", value={"error": "Benchmark '<uuid>' não encontrado."})],
            ),
        },
    )
    @action(detail=True, methods=["post"], url_path="avaliar")
    def avaliar(self, request, pk=None):
        benchmark = self.get_object()
        force = bool(request.data.get("forcar_reavaliacao", False))

        logger.info(
            "Avaliação de qualidade solicitada",
            extra={"benchmark_id": str(benchmark.id), "forced_reevaluation": force},
        )

        try:
            data = QualityJudgeService().evaluate_benchmark(benchmark, force=force)
        except RuntimeError as e:
            logger.warning(
                "Avaliação de qualidade rejeitada",
                extra={"benchmark_id": str(benchmark.id), "error": str(e)},
            )
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(data)

    @extend_schema(
        tags=["Benchmarks"],
        summary="Consultar avaliações de qualidade já feitas (US-22)",
        description=(
            "Retorna o estado persistido das avaliações de um benchmark — a avaliação corrente "
            "(mais recente, FR-008) por execução, mais o motivo por trás de cada execução "
            "inelegível — sem nenhuma chamada ao juiz de IA (somente leitura, sem custo, SC-003). "
            "Ver `specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md`."
        ),
        responses={
            200: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Estado persistido — ver contracts/avaliar-qualidade.md.",
                examples=[
                    OpenApiExample(
                        "Benchmark já avaliado",
                        value={
                            "benchmark_id": "<uuid>",
                            "current": [{"execution_id": "<uuid>", "score": 0.9, "rationale": "...", "judge_model": "gemini-2.5-flash", "evaluated_at": "2026-08-18T14:32:00Z"}],
                            "missing_ground_truth": [], "not_completed": [], "never_evaluated": [],
                        },
                    ),
                ],
            ),
            404: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description="Benchmark inexistente.",
                examples=[OpenApiExample("Não encontrado", value={"error": "Benchmark '<uuid>' não encontrado."})],
            ),
        },
    )
    @action(detail=True, methods=["get"], url_path="avaliacoes")
    def avaliacoes(self, request, pk=None):
        benchmark = self.get_object()
        data = QualityJudgeService().get_current_evaluations(benchmark)
        return Response(data)