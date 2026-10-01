# Research: Desempenho do Orquestrador e Reprodutibilidade dos Resultados (RNF-01/RNF-02)

Levantamento feito lendo o código já existente (`Backend/benchmarks`, `Backend/ollama_metrics`, `Backend/execucao_benchmark`), não hipóteses — cada decisão referencia o arquivo/padrão real que ela reaproveita.

## Decisão 1 — Como medir o overhead do orquestrador (RNF-01)

**Decisão**: Reaproveitar o mesmo padrão de `ResourceSampler`/`medir_recursos_durante` (`ollama_metrics/services.py`, US-15) já usado para amostrar o container do modelo, mas apontando para o **processo atual do orquestrador** (`psutil.Process(os.getpid())` — o processo Django/worker que roda `BenchmarkExecutor`), amostrado na mesma janela de tempo (`_process_task`, em paralelo à amostragem existente do container).

**Rationale**: `medir_recursos_durante()` já isola "iniciar sampler → rodar função → parar sampler → devolver amostras" como uma função genérica; não mede necessariamente o container do Ollama, mede o que for passado. Duplicar essa mecânica para o processo local é a menor mudança possível (sem nova dependência, sem novo loop de amostragem do zero) e mede exatamente o processo que orquestra a chamada — não o container do modelo, que já é medido à parte (US-15).

**Alternativas consideradas**:
- Medir o overhead do container Docker do Ollama (cgroup) contra o container do orquestrador → rejeitado: o orquestrador (backend Django) não roda dentro do mesmo container restrito medido por `docker stats`; ele é o processo host/serviço que orquestra os containers. Medir "outro container" não responde à pergunta de RNF-01 (custo da ferramenta de orquestração).
- Instrumentar com uma lib de profiling externa (ex.: `py-spy`) → rejeitado por complexidade desnecessária (constituição, princípio VI); `psutil` já é dependência do projeto (US-15/US-15b) e mede CPU%/RSS de um processo com uma linha.

## Decisão 2 — Granularidade e persistência da amostra de overhead

**Decisão** (já fixada na clarificação da spec): por célula (`Execution`), não por benchmark inteiro. Novo model `OrchestratorOverheadSample` em `ollama_metrics/models.py`, espelhando exatamente a forma de `ResourceUsageSample` (mesmos campos `peak_ram_mb`/`avg_cpu_percent`/`sample_count`/`sampling_method`, chave por `execution_id` + `repetition_number`).

**Rationale**: reaproveita 100% do padrão de dados já validado pela US-15 (mesma tabela de decisões de chave, mesma forma de agregação, mesma superfície de consulta). Uma tabela nova e paralela é mais simples de auditar do que sobrecarregar `ResourceUsageSample` com uma segunda origem de amostra (container vs. processo local) misturada nas mesmas colunas.

**Alternativas consideradas**:
- Acrescentar colunas `orchestrator_cpu_percent`/`orchestrator_ram_mb` direto em `ResourceUsageSample` → rejeitado: essa tabela já documenta explicitamente que mede o *container do modelo*; misturar a origem "processo local" nas mesmas colunas quebra essa garantia e obrigaria a duplicar `sampling_method` com semântica ambígua.
- Persistir só o agregado por benchmark → rejeitado pela clarificação (granularidade por célula já decidida).

## Decisão 3 — Como expressar o overhead como % do orçamento do perfil (FR-003/FR-004)

**Decisão**: cálculo feito em tempo de leitura (não persistido), dividindo `avg_cpu_percent` da amostra de overhead pelo orçamento de CPU do perfil daquela célula (`hardware_profile.vcpus * 100`) e `peak_ram_mb` pelo `hardware_profile.ram_mb`; comparado a um limiar configurável (`settings.ORCHESTRATOR_OVERHEAD_THRESHOLD_PERCENT`, default `5`, alinhado à SC-002/Assumptions do spec).

**Rationale**: o mesmo padrão já usado em `_diff_config`/`_compare_performance` (US-20b, US-21) de computar tudo sob demanda a partir de dados persistidos, sem duplicar dado derivado em banco. Como o perfil de uma célula é imutável a partir do momento em que a `Execution` é criada (FK direta), o cálculo é determinístico e não corre risco de "orçamento errado" mesmo com benchmarks multi-perfil.

## Decisão 4 — Onde expor o overhead nos resultados já existentes

**Decisão**: adicionar um bloco `orchestrator_overhead` por célula em `BenchmarkExecutor.generate_results()` (mesmo método que já monta `cells`, US-20a) e em `ResultsExportService.build_export_dict()` (US-19/US-18), ao lado de `resource_metrics` já existente.

**Rationale**: reaproveita os pontos de agregação e exportação já existentes (nenhuma rota nova é necessária para RNF-01) — só estende o payload, seguindo o padrão aditivo já usado pelas features anteriores (ex.: US-20b decidiu explicitamente ser aditivo, não substitutivo, ao adicionar o teste estatístico ao lado do `favorable` já existente).

## Decisão 5 — Como capturar versão do Docker e do Ollama (RNF-02)

**Decisão**: no início de `BenchmarkExecutor.execute_all()` (antes do loop de perfis, uma vez por rodada), capturar:
- Docker: `docker.from_env().version()["Version"]` — o mesmo client Docker já instanciado por `ExecutorDeContainer` (`execucao_benchmark/services.py`).
- Ollama: `GET /api/version` no container Ollama restrito recém-subido daquele perfil (mesmo host `http://{container_name}:11434` já usado por `OllamaService` em `_run_profile_cells`), lido antes da primeira célula daquele perfil.

Qualquer falha nessas chamadas é capturada e o campo correspondente é marcado como indeterminado (FR-008), sem abortar o benchmark.

**Rationale**: os dois clients (Docker SDK e Ollama HTTP) já existem e já são inicializados nesses pontos exatos do fluxo — não é necessário introduzir nenhuma dependência nova nem endpoint novo, só uma leitura adicional de um dado que os dois serviços já expõem nativamente.

**Alternativas consideradas**:
- Capturar a versão do Ollama uma única vez no nível do benchmark (não por perfil) → rejeitado: cada perfil sobe seu **próprio** container Ollama (`container_name = f"ollama-{profile.name}"`); a imagem pode diferir entre perfis (mesmo improvável no fluxo atual), então capturar por perfil é mais correto e não custa uma chamada extra relevante.

## Decisão 6 — Onde persistir o snapshot de ambiente e de configuração-base por rodada (imutabilidade, FR-006; base para FR-009/FR-013)

**Decisão**: novo model `RunEnvironmentSnapshot` no app `benchmarks`, com `benchmark` (FK) + `run_number` (mesmo contador já usado por `Execution.run_number`/`BenchmarkConfig.current_run_number`, US-011c) como chave, `unique_together`. Escrita única (sem `update`) — mesma disciplina de imutabilidade já aplicada em `BenchmarkConfiguration.save()` (bloqueio de segunda escrita no mesmo `pk`). Além de `docker_version`/`ollama_version` (FR-005), o model também grava um campo `generation_parameters_snapshot` (JSON, via `GenerationParameters.to_dict()` — método já existente, nenhum código novo de serialização necessário) capturado no mesmo instante.

**Rationale (revisado após /speckit-analyze, achado C1)**: `run_number` já é o identificador de "uma rodada de execução" no domínio (011c) — reaproveitá-lo evita inventar um novo conceito de "execução" para RNF-02. **Um `BenchmarkConfig` não tem nenhuma proteção contra edição entre rodadas** (`BenchmarkViewSet` é um `ModelViewSet` padrão, sem *guard* de status) — ou seja, nada impede o usuário de alterar `generation_parameters` (temperature/seed/num_predict/num_ctx), prompts ou perfis entre uma rodada e a próxima. Sem capturar esse estado por rodada, a checagem de "mesma configuração-base" (FR-009/FR-013) ficaria sempre "idêntica por construção" (as duas rodadas apontam para o mesmo FK ao vivo), mesmo quando o valor real usado em cada rodada foi diferente — o que tornaria FR-013 inaplicável na prática. Capturar `generation_parameters_snapshot` por rodada, no mesmo model e no mesmo instante que as versões de Docker/Ollama, fecha essa lacuna sem introduzir um segundo mecanismo de imutabilidade.

**Alternativas consideradas**:
- Guardar a versão em cada `Execution` individualmente → rejeitado: redundante (todas as células de uma mesma rodada compartilham o mesmo snapshot de ambiente) e dificulta a checagem de imutabilidade por linha.
- Reaproveitar `BenchmarkConfiguration` (snapshot de config existente, US-08) para guardar também versões → rejeitado: `BenchmarkConfiguration` é um snapshot **opcional** (`BenchmarkConfig.snapshot` é nullable) e é criado sob ação explícita do usuário (salvar configuração), não a cada execução; versões de ambiente e configuração-base precisam existir sempre que uma rodada roda, mesmo sem o usuário ter salvo a config.
- Não capturar `generation_parameters_snapshot` e assumir que "mesmo `BenchmarkConfig`" implica "mesma configuração-base" → **rejeitado** (era a decisão original desta seção, invalidada pelo achado C1 do `/speckit-analyze`): falso sempre que o benchmark é editado entre rodadas, já que nada no sistema impede essa edição.

## Decisão 7 — Como decidir "mesma configuração-base" e desenhar a verificação de reprodutibilidade (US3)

**Decisão**: a verificação de reprodutibilidade opera sobre **duas rodadas (`run_number`) do mesmo `BenchmarkConfig`** — reaproveitando diretamente o mecanismo de reexecução já existente (011c: `prepare_executions()` incrementa `current_run_number` a cada reexecução genuína, preservando rodadas antigas). Novo serviço `ReproducibilityService.check(benchmark, run_a, run_b)`, em duas etapas distintas:

1. **Gate de configuração-base (FR-009/FR-013 — bloqueante)**: antes de qualquer cálculo estatístico, compara entre `run_a` e `run_b`:
   - os conjuntos de `model_id`/`hardware_profile_id`/`prompt_id` distintos usados por cada rodada (via `Execution.objects.filter(run_number=X).values_list(...)`  — já suficiente, pois cada `Execution` referencia o model/perfil/prompt efetivamente usado naquela célula);
   - os dois `RunEnvironmentSnapshot.generation_parameters_snapshot` (Decisão 6).
   Se qualquer aspecto divergir, `check()` levanta um erro dedicado (ex.: `ConfigBaseMismatchError`) listando os aspectos divergentes — a view traduz isso em `400` (FR-013). Só quando este gate passa o método segue para a etapa 2.
2. **Comparação de resultado (FR-010/FR-011 — não bloqueante)**: reaproveita `AnalyticsService.get_warm_latencies()` + `AnalyticsService.mann_whitney_u()` (US-20b, stdlib puro — sem scipy/numpy) para o veredito de equivalência estatística de latência; compara `docker_version`/`ollama_version` dos dois `RunEnvironmentSnapshot` e a lista de `exact_version` dos modelos (já existente em `SlmModel.get_exact_version()`), sinalizando divergência de **ambiente** (FR-011, distinto do gate de configuração-base da etapa 1) no mesmo formato de `_diff_config` (US-21) — aqui apenas informativo, nunca bloqueia.

**Rationale**: separar as duas etapas espelha a distinção que o próprio spec faz entre FR-013 (configuração-base — bloqueia) e FR-011 (ambiente Docker/Ollama — só sinaliza). Reaproveitar `run_number` evita exigir que o usuário duplique o benchmark inteiro só para testar reprodutibilidade (ver alternativas rejeitadas abaixo) e é a interpretação mais direta de "reexecutar uma configuração salva" (FR-012, já suportado por 011c).

**Alternativas consideradas**:
- Reaproveitar `BenchmarkComparisonService.compare()` tal como está, comparando dois `BenchmarkConfig` diferentes que o usuário duplicou manualmente → rejeitado: obrigaria o usuário a duplicar todo o benchmark (modelos, perfis, prompts, parâmetros) só para testar reprodutibilidade, quando o sistema já tem uma forma nativa de reexecutar a mesma configuração (011c). Também não usaria `run_number`, deixando o histórico de rodadas de 011c sem função nesta feature.
- Permitir comparar rodadas de `BenchmarkConfig`s diferentes → rejeitado pela definição de "mesma configuração-base" da spec (Assumptions): a comparação de reprodutibilidade pressupõe a mesma configuração, verificável pelo gate da etapa 1 independentemente de quantos `BenchmarkConfig`s estarem envolvidos — mas restringir a um único `BenchmarkConfig` (mesmo `id`) mantém o desenho simples (YAGNI) e alinhado ao verbo "reexecutar" do backlog (FR-012), sem perder nada: qualquer divergência de config ainda é pega pelo gate.
- Assumir "mesmo `BenchmarkConfig`" ⇒ "mesma configuração-base" sem checagem explícita → **rejeitado** (achado C1 do `/speckit-analyze`): falso sempre que o benchmark é editado entre rodadas, já que `BenchmarkViewSet` não bloqueia essa edição.

## Decisão 8 — Novo endpoint da API

**Decisão**: `GET /api/v1/benchmarks/benchmarks/{id}/reprodutibilidade/?run_a=<N>&run_b=<M>` como `@action` em `BenchmarkViewSet`, no mesmo padrão de `comparar` (US-21, `url_path="comparar"`) e `matriz-comparativa` (US-20c). Quando `run_a`/`run_b` são omitidos, default para as duas rodadas mais recentes (`current_run_number` e `current_run_number - 1`). Dois casos distintos de `400`, não confundir um com o outro: (a) rodada inexistente ou ainda não concluída — validação de API, sem FR numerado dedicado; (b) configuração-base divergente entre `run_a` e `run_b` — este sim é o caso coberto por **FR-013** (Decisão 7, etapa 1).

**Rationale**: mantém consistência com as rotas já existentes no mesmo `ViewSet` (nomes de ação em português, kebab-case, `detail=True`/`False` conforme o recurso primário). A separação explícita dos dois casos de `400` corrige o achado I1 do `/speckit-analyze` (citação de FR-013 estava associada ao caso errado).

## Sumário de dependências

Nenhuma dependência nova. Reaproveitados: `psutil` (já em `requirements.txt`, US-15), `docker` SDK (já em uso por `execucao_benchmark`), client HTTP já embutido no fluxo do `OllamaService`/`httpx` (já em uso para chamadas Ollama), aritmética estatística stdlib já implementada em `AnalyticsService.mann_whitney_u` (US-20b, sem scipy/numpy por decisão de research.md daquela spec).
