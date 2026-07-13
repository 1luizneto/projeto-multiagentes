---
description: "Task list for US-10 — Iniciar Execução de Benchmark"
---

# Tasks: Iniciar Execução de Benchmark

**Input**: Design documents from `specs/010-iniciar-execucao-benchmark/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos distintos, sem dependências incompletas)
- **[Story]**: A qual User Story pertence ([US1], [US2], [US3], [US4])

---

## Phase 1: Setup

**Purpose**: Nenhuma setup adicional necessária — projeto Django já está rodando, apps `benchmarks`, `hardware_profiles`, `execucao_benchmark` e `ollama_metrics` já existem.

> ✅ Pular direto para Phase 2.

---

## Phase 2: Foundational (Pré-requisito bloqueante)

**Purpose**: Criar o schema (M2M + FK) e os primitivos de container de longa duração antes de qualquer user story. Sem isso, nenhuma das 4 user stories tem onde persistir a associação de perfil nem como restringir uma inferência de verdade.

**⚠️ CRÍTICO**: Nenhuma user story pode ser implementada/testada antes desta fase.

- [ ] T001 Em `Backend/config/settings.py`: adicionar `MAX_HARDWARE_PROFILES_PER_BENCHMARK = 5` (próximo às demais constantes de configuração do projeto) e adicionar as chaves `"benchmarks"` e `"execucao_benchmark"` em `LOGGING["loggers"]`, com a mesma configuração já usada por `"hardware_profiles"` (`handlers: ["console_json"], level: "INFO", propagate: False`)
- [ ] T002 [P] Em `Backend/benchmarks/models/benchmark_config.py`: adicionar campo `hardware_profiles = models.ManyToManyField("hardware_profiles.HardwareProfile", related_name="benchmarks")` na classe `BenchmarkConfig` (import de `HardwareProfile` via string, sem import direto, para não criar dependência circular entre apps)
- [ ] T003 [P] Em `Backend/benchmarks/models/execution.py`: adicionar campo `hardware_profile = models.ForeignKey("hardware_profiles.HardwareProfile", on_delete=models.SET_NULL, null=True, blank=True, related_name="executions")` na classe `Execution`
- [ ] T004 Gerar a migration com `cd Backend && python manage.py makemigrations benchmarks`; revisar o arquivo gerado em `Backend/benchmarks/migrations/` e confirmar que contém apenas: (1) criação da tabela M2M intermediária de `hardware_profiles` em `BenchmarkConfig`; (2) `AddField` de `hardware_profile` (nullable) em `Execution` — sem backfill de dados (depende de T002, T003)
- [ ] T005 [P] Em `Backend/execucao_benchmark/services.py`, na classe `ExecutorDeContainer`: adicionar método `iniciar_servico_restrito(self, imagem, perfil, portas, volumes=None, comando=None)` — context manager (`@contextmanager`) que cria o container com `detach=True`, `nano_cpus=int(perfil.cpu * 1_000_000_000)`, `mem_limit=f"{perfil.memoria_mb}m"`, `memswap_limit` (mesma lógica de `rodar_container`), mais `ports=portas` e `volumes=volumes`; **não** chama `container.wait()` (diferente de `rodar_container`); dá `container.reload()` e faz `yield container`; no `finally`, reaproveita a mesma lógica de teardown de `rodar_container` (stop se `running`, `remove(force=True)`, log de erro se falhar). Adicionar também `obter_porta_publicada(self, container, porta_interna="11434/tcp")` — faz `container.reload()` e lê `container.attrs["NetworkSettings"]["Ports"][porta_interna][0]["HostPort"]`, retornando a porta do host como string
- [ ] T006 [P] Em `Backend/execucao_benchmark/tests.py`: adicionar testes para `iniciar_servico_restrito` e `obter_porta_publicada`, mockando `docker.from_env()` (mesmo padrão dos testes existentes de `ExecutorDeContainer`) — verificar que `containers.run` é chamado com `nano_cpus`, `mem_limit`, `ports` e `volumes` corretos; verificar que `container.wait()` **não** é chamado (diferente do teste de `rodar_container`); verificar que o teardown (`stop`/`remove`) acontece ao sair do `with`; verificar que `obter_porta_publicada` lê corretamente a porta simulada em `container.attrs`

**Checkpoint**: Schema pronto (perfis associáveis a benchmarks, execuções referenciam o perfil usado) e primitivo de container de longa duração pronto e testado — pode prosseguir com as User Stories.

---

## Phase 3: User Story 1 — Associar Perfis de Hardware ao Benchmark (Priority: P1) 🎯 MVP (parte 1)

**Goal**: `BenchmarkConfig` aceita e valida `hardware_profiles` (mínimo 1, máximo `settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK`).

**Independent Test**: Criar um benchmark via POST com `hardware_profiles: [1, 2]` → 201 com os perfis expandidos na resposta; repetir com `hardware_profiles: []` → 400; repetir com 6 ids → 400.

### Implementação — US1

- [ ] T007 [US1] Em `Backend/benchmarks/services/configuration_validator.py`: adicionar `validate_hardware_profiles(profiles: list[HardwareProfile] | Any) -> None` (staticmethod, mesmo padrão de `validate_3_models_limit`) — usa `len(profiles)` ou `.count()`, rejeita com `ValidationError({"hardware_profiles": ...})` se `count < 1` ou `count > settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK`; importar `HardwareProfile` de `hardware_profiles.models` e `settings` de `django.conf`; chamar `cls.validate_hardware_profiles(list(benchmark.hardware_profiles.all()))` dentro de `validate_full_benchmark`
- [ ] T008 [US1] Em `Backend/benchmarks/serializers/benchmark_serializer.py`: adicionar campo `hardware_profiles = serializers.PrimaryKeyRelatedField(many=True, queryset=HardwareProfile.objects.all())` (import de `HardwareProfile` de `hardware_profiles.models`); adicionar `"hardware_profiles"` em `Meta.fields`; adicionar método `validate_hardware_profiles(self, value)` que rejeita se `not (1 <= len(value) <= settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK)` (mesmo padrão de `validate_slm_models`); em `create()`, extrair `hardware_profiles_data = validated_data.pop("hardware_profiles")` e chamar `benchmark.hardware_profiles.set(hardware_profiles_data)` (mesmo padrão de `slm_models`); em `update()`, tratar `hardware_profiles` da mesma forma que `slm_models` hoje (ignorado/pop, já que `update()` atual não reaplica M2M — manter consistência com o comportamento existente); em `to_representation()`, expandir `rep["hardware_profiles"]` usando `HardwareProfileSerializer(instance.hardware_profiles.all(), many=True).data` (import de `hardware_profiles.serializers.HardwareProfileSerializer`)
- [ ] T009 [P] [US1] Em `Backend/tests/benchmarks/` (arquivo de teste do serializer/view de benchmark existente, ou novo `test_benchmark_hardware_profiles.py`): `test_create_with_one_profile_returns_201_expanded` (POST com 1 perfil, assert 201, assert `hardware_profiles` na resposta contém id+name+vcpus+ram_display); `test_create_with_multiple_profiles_returns_201` (2+ perfis, todos presentes na resposta); `test_create_without_profiles_returns_400`; `test_create_with_more_than_max_profiles_returns_400` (usar `override_settings(MAX_HARDWARE_PROFILES_PER_BENCHMARK=...)` ou criar `MAX_HARDWARE_PROFILES_PER_BENCHMARK + 1` perfis de teste)

**Checkpoint**: Perfis de hardware podem ser associados a um benchmark via API, com validação de mínimo/máximo. Rodar `pytest tests/benchmarks/ -v`.

---

## Phase 4: User Story 2 — Executar a Matriz Completa Sob Restrição de Hardware (Priority: P1) 🎯 MVP (parte 2)

**Goal**: `POST .../executar/` monta a matriz modelo × perfil × prompt × N, roda estritamente sequencial, e cada célula é disparada contra um container Ollama restrito ao perfil correspondente (reaproveitando `ExecutorDeContainer.iniciar_servico_restrito` da Phase 2).

**Independent Test**: Criar um benchmark com 1 modelo, 2 perfis, 1 prompt, N=2; iniciar a execução; verificar que 4 `Execution` são criadas e processadas, cada uma com `hardware_profile` preenchido, e que os dois perfis nunca têm containers ativos simultaneamente.

### Implementação — US2

- [ ] T010 [US2] Em `Backend/benchmarks/services/benchmark_executor.py`, `prepare_executions`: adicionar a dimensão de perfil ao loop de criação — `for profile in benchmark.hardware_profiles.all(): for model in models: for prompt in prompts: for attempt in range(1, total_attempts + 1):`, passando `hardware_profile=profile` ao criar cada `Execution`
- [ ] T011 [US2] Em `benchmark_executor.py`, `_build_task_payload`: incluir `"hardware_profile_id": str(exec_obj.hardware_profile_id)`, `"profile_vcpus": exec_obj.hardware_profile.vcpus`, `"profile_ram_mb": exec_obj.hardware_profile.ram_mb`, `"profile_name": exec_obj.hardware_profile.name` no dicionário retornado (depende de T010)
- [ ] T012 [US2] Em `benchmark_executor.py`, `_process_task`: adicionar parâmetro `ollama_service: OllamaService | None = None` (default `None` → usa `self.ollama`, preservando o comportamento atual onde ainda chamado sem esse argumento); usar `svc = ollama_service or self.ollama` no lugar de `self.ollama.generate_response`/`self.ollama.multimodal_chat`; distinguir falha por OOM (nova exceção `OOMError` interna, ou checagem de uma flag passada pelo chamador) das demais exceções — falha por OOM retorna direto `ExecutionStatus.FAILED` com mensagem `f"Execução interrompida por limite de memória (OOM) imposto pelo perfil '{task['profile_name']}'."`, **sem** entrar no loop de `max_retries` (ver `research.md`, Decisão 4)
- [ ] T013 [US2] Em `benchmark_executor.py`: adicionar método privado `_run_profile_cells(self, profile, tasks, options) -> None` — abre `ExecutorDeContainer().iniciar_servico_restrito(imagem="ollama/ollama", perfil=HardwareSimples(cpu=profile.vcpus, memoria_mb=profile.ram_mb), portas={"11434/tcp": None}, volumes={os.path.expanduser("~/.ollama"): {"bind": "/root/.ollama", "mode": "ro"}})` (import de `HardwareSimples`/`ExecutorDeContainer` de `execucao_benchmark.services`); após abrir o container, obtém a porta publicada (`obter_porta_publicada`) e aguarda o Ollama ficar pronto fazendo poll de `OllamaService(host=f"http://localhost:{porta}").test_connection()` com timeout (ex.: até 30s, intervalo 1s); cria o `OllamaService` apontado pra essa porta; para cada task da lista, chama `self._process_task(task, options, ollama_service=svc)` sequencialmente e persiste o resultado (`Execution.objects.filter(pk=exec_id).update(**result_data)`); se detectar OOM no container (`executor.verificou_oom(container)`) após uma célula, sai do `with` (encerrando o container atual), reabre um novo container do mesmo perfil (chamando a si mesmo recursivamente ou em loop) e continua as tasks restantes daquele perfil, sem repetir a célula que falhou (depende de T005, T011, T012)
- [ ] T014 [US2] Em `benchmark_executor.py`, `execute_all`: no início do método, se `benchmark.hardware_profiles.exists()`: (1) checar `execucao_benchmark.services.docker_esta_rodando()` — se `False`, `raise RuntimeError("Ambiente de restrição de hardware (Docker) indisponível — não é possível iniciar a execução.")`; (2) ignorar o parâmetro `strategy` recebido — forçar processamento sequencial; agrupar as `pending_qs` por `hardware_profile_id` (ex.: `itertools.groupby` numa queryset ordenada por `hardware_profile_id`, ou um loop simples por `benchmark.hardware_profiles.all()` filtrando `pending_qs.filter(hardware_profile=profile)`); para cada perfil, montar a lista de `tasks_payload` daquele perfil e chamar `self._run_profile_cells(profile, tasks, options)`; se `benchmark.hardware_profiles` estiver vazio, manter o `raise RuntimeError("É necessário associar ao menos um perfil de hardware antes de iniciar a execução.")` (FR-002) **antes** de qualquer criação de célula (depende de T010, T013)
- [ ] T015 [US2] Em `Backend/benchmarks/views/benchmark_viewset.py`, action `execute`: adicionar tratamento para as novas mensagens de erro de `RuntimeError` levantadas por `execute_all` — se a mensagem indicar Docker indisponível, retornar `status.HTTP_503_SERVICE_UNAVAILABLE`; se indicar falta de perfil, retornar `status.HTTP_400_BAD_REQUEST`; manter o `except RuntimeError` genérico existente (409, "já em execução") como fallback para as demais mensagens (depende de T014)

### Testes — US2

- [ ] T016 [P] [US2] Em `Backend/tests/benchmarks/test_executor.py`: `test_prepare_executions_creates_full_matrix_with_profiles` — benchmark com 2 modelos, 2 perfis, 1 prompt, N=3 → assert `Execution.objects.count() == 12` (2×2×1×3) e que todo `Execution.hardware_profile` está preenchido com um dos 2 perfis
- [ ] T017 [P] [US2] Em `test_executor.py`: `test_execute_all_forces_sequential_when_profiles_present` — mockar `ExecutorDeContainer`/`iniciar_servico_restrito`; chamar `execute_all(benchmark, strategy="PARALLEL_4")` num benchmark com perfis; assertar que o `ThreadPoolExecutor` **não** é usado (ou que os containers de perfis diferentes nunca coexistem — verificar via mock que o segundo `iniciar_servico_restrito` só é chamado depois do primeiro `__exit__`)
- [ ] T018 [P] [US2] Em `test_executor.py`: `test_oom_failure_has_no_retry_and_restarts_container` — mockar `verificou_oom` retornando `True` numa célula; assertar que essa `Execution` fica `FAILED` com mensagem de OOM, que `_process_task`/o cliente Ollama **não** foi chamado múltiplas vezes para essa célula (sem retry), e que um novo container é iniciado (segunda chamada a `iniciar_servico_restrito`) antes de processar a próxima célula pendente do mesmo perfil
- [ ] T019 [P] [US2] Em `test_executor.py` ou `Backend/tests/benchmarks/test_benchmark_view.py`: `test_execute_without_profile_returns_400` (benchmark sem `hardware_profiles` → `POST .../executar/` retorna 400); `test_execute_with_docker_unavailable_returns_503` (mockar `docker_esta_rodando` retornando `False` → 503)
- [ ] T020 [P] [US2] Em `test_executor.py`: `test_ollama_service_targets_profile_container_port` — mockar `obter_porta_publicada` retornando uma porta fake; assertar que o `OllamaService` usado nas chamadas daquele perfil foi instanciado com `host="http://localhost:<porta fake>"`, não com o cliente padrão do host

**Checkpoint**: Matriz completa (modelo × perfil × prompt × N) processada estritamente sequencial, cada célula restrita ao perfil correto, OOM tratado sem retry com reinício do container. Rodar `pytest tests/benchmarks/ execucao_benchmark/tests.py -v`.

---

## Phase 5: User Story 3 — Acompanhar o Progresso da Execução (Priority: P2)

**Goal**: `GET .../progresso/` reflete corretamente o total real da matriz (incluindo a dimensão de perfis) a qualquer momento da execução.

**Independent Test**: Iniciar uma execução com 2 perfis e consultar `/progresso/` — `total_executions` deve ser M×P×K×N e `completed` deve crescer conforme as células (de qualquer perfil) terminam.

> `get_progress()` já calcula `total`/`completed`/`failed`/`cancelled`/`pending` a partir de `benchmark.executions.count()` e `.filter(status=...)` — nenhuma mudança de código de produção é necessária nesta fase; o comportamento correto é consequência direta da Phase 4 (T010, T014). Esta fase é só de verificação.

### Testes — US3

- [ ] T021 [US3] Em `Backend/tests/benchmarks/test_executor.py`: `test_get_progress_reflects_matrix_with_profiles` — benchmark com 2 modelos, 2 perfis, 1 prompt, N=2 (total=8); processar metade das células manualmente (`Execution.objects.filter(...)[:4].update(status=COMPLETED)`); chamar `get_progress(benchmark)`; assertar `total_executions == 8`, `completed == 4`, `percentage == 50.0`

**Checkpoint**: Progresso reportado corretamente reflete a matriz com perfis, sem mudança de código de produção. Rodar `pytest tests/benchmarks/test_executor.py -v`.

---

## Phase 6: User Story 4 — Persistir e Associar os Resultados à Configuração (Priority: P2)

**Goal**: Cada resultado individual consultável via API referencia explicitamente o perfil de hardware usado naquela célula, e os resultados continuam acessíveis após o container daquele perfil ser encerrado.

**Independent Test**: Executar um benchmark até a conclusão; consultar `GET /api/v1/benchmarks/execucoes/?benchmark=<id>`; cada execução deve trazer `hardware_profile` e `hardware_profile_name`, mesmo depois do container correspondente já ter sido removido.

### Implementação — US4

- [ ] T022 [US4] Em `Backend/benchmarks/serializers/execution_serializer.py`: adicionar `hardware_profile_name = serializers.CharField(source="hardware_profile.name", read_only=True, default=None)` (mesmo padrão de `model_name`/`prompt_label`); adicionar `"hardware_profile"` (já existe como campo de model, só precisa entrar em `Meta.fields`) e `"hardware_profile_name"` em `Meta.fields`

### Testes — US4

- [ ] T023 [P] [US4] Em `Backend/tests/benchmarks/test_execution_serializer.py` (ou arquivo equivalente já existente): `test_execution_serializer_includes_hardware_profile` — serializar uma `Execution` com `hardware_profile` preenchido, assertar que `hardware_profile` (id) e `hardware_profile_name` aparecem na saída
- [ ] T024 [P] [US4] Em `Backend/tests/benchmarks/test_executor.py`: `test_results_persist_after_container_teardown` — executar um benchmark completo (mocks), garantir que `iniciar_servico_restrito` foi encerrado (context manager saiu) para todos os perfis, então consultar `Execution.objects.filter(benchmark=benchmark)` diretamente do banco e assertar que todos os campos (`generated_response`, `response_time`, `hardware_profile`, etc.) continuam íntegros

**Checkpoint**: Resultados individuais rastreáveis por perfil via API, persistência sobrevive ao ciclo de vida dos containers. Rodar `pytest tests/benchmarks/ -v`.

---

## Phase Final: Polish & Cross-Cutting Concerns

- [ ] T025 [P] Validar logging estruturado (Princípio III da constituição): em `benchmark_executor.py` e `execucao_benchmark/services.py`, confirmar que início/fim de processamento de cada perfil, cada célula, e cada evento de OOM são logados via `logger.info`/`logger.warning` com contexto (`benchmark_id`, `hardware_profile_id`, `execution_id`) — usando os loggers `"benchmarks"`/`"execucao_benchmark"` configurados em T001
- [ ] T026 Rodar a suíte completa: `cd Backend && .\.venv\Scripts\pytest tests/ execucao_benchmark/tests.py -v` — todos os testes (existentes + novos desta US) devem passar sem regressões
- [ ] T027 Validar os 8 cenários de `specs/010-iniciar-execucao-benchmark/quickstart.md` manualmente, com Docker e Ollama rodando no host

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 2 (Foundational)**: Começa imediatamente — sem pré-requisitos. BLOQUEIA todas as user stories.
- **Phase 3 (US1)**: Depende de T001–T006 (Phase 2)
- **Phase 4 (US2)**: Depende de T001–T006 (Phase 2) e de T007–T008 (Phase 3 — a matriz só existe se `hardware_profiles` puder ser associado e validado)
- **Phase 5 (US3)**: Depende de T010, T014 (Phase 4) — é só verificação, sem código novo
- **Phase 6 (US4)**: Depende de T003 (Phase 2, campo `hardware_profile` em `Execution`) e T010 (Phase 4, campo populado de fato)
- **Phase Final**: Depende de todas as fases anteriores

### Dependências dentro de cada fase

```
T002, T003 → T004 (models → migration)
T005 → T006 (container primitivo → testes)
T007 → T008 (validador → serializer usa a mesma regra)
T008 → T009 (endpoint pronto → testes)
T010 → T011 → T012 → T013 → T014 → T015 (matriz → payload → processamento → orquestração por perfil → execute_all → view)
T014 → T016, T017, T018, T019, T020 (execute_all pronto → testes em paralelo)
T003, T010 → T022 (campo existe e é populado → serializer expõe)
T022 → T023 (serializer pronto → teste)
T014 → T024 (execução pronta → teste de persistência pós-teardown)
```

### Oportunidades de Paralelismo

- T002, T003 (arquivos de model distintos) em paralelo
- T005, T006 podem ser feitos em paralelo com T002/T003 (arquivos/apps distintos), mas T006 depende de T005
- T016–T020 (todos em `test_executor.py`, casos independentes) em paralelo entre si depois de T014 pronto
- T023, T024 em paralelo depois de T022

---

## Parallel Example: User Story 2 (depois de T014 pronto)

```
Paralelo A: T016 — matriz completa com perfis
Paralelo B: T017 — sequencialidade forçada mesmo com PARALLEL_4
Paralelo C: T018 — OOM sem retry + reinício de container
Paralelo D: T019 — 400 sem perfil / 503 sem Docker
Paralelo E: T020 — OllamaService aponta pra porta do container certo
```

---

## Implementation Strategy

### MVP (User Stories 1 + 2 — as duas P1)

1. Completar Phase 2: T001 → T005/T006 (schema + primitivo de container são pré-requisito de segurança de dados/isolamento, não podem ser pulados)
2. Completar Phase 3 (US1): T007 → T008 → T009
3. Completar Phase 4 (US2): T010 → T015, depois T016–T020
4. **PARAR E VALIDAR**: `pytest tests/benchmarks/ execucao_benchmark/tests.py -v` + cenários 1, 3, 4, 5 do `quickstart.md`
5. Demonstrar uma execução real com 2 perfis, sequencial, restrita, sem chamar o Ollama do host diretamente

### Entrega Incremental

1. Phase 2 → schema + container de longa duração prontos → pré-requisito para tudo
2. Phase 3 → US1 pronta (perfis associáveis e validados) → demo
3. Phase 4 → US2 pronta (matriz completa, sequencial, restrita, OOM tratado) → demo — **MVP completo aqui**
4. Phase 5 → US3 confirmada (progresso correto, sem código novo) → demo
5. Phase 6 → US4 pronta (resultados rastreáveis por perfil) → demo
6. Polish → entrega final

---

## Notes

- [P] = arquivos distintos ou casos de teste independentes no mesmo arquivo, sem dependências incompletas
- US3 não tem tasks de implementação — o comportamento correto é emergente de US2 (mesmo padrão da US3 do spec `003-excluir-perfil-hardware`, onde uma user story só precisava de teste de confirmação sobre código já pronto por outra fase)
- T012–T014 são o núcleo de risco técnico desta US (ver `plan.md` → Complexity Tracking) — vale implementar e testar isoladamente (T016–T020) antes de integrar com a view (T015)
- `execute_next` (método existente, não usado por nenhuma view) **não** é alterado nesta US — está fora do escopo por não ser exercido pelo endpoint `/executar/` usado pelo `BenchmarkViewSet` (YAGNI, ver `plan.md`)
- A imagem `ollama/ollama` (T013) é a imagem oficial do Ollama — nenhuma imagem customizada é construída nesta US
