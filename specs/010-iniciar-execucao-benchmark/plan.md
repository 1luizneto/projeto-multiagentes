# Implementation Plan: Iniciar Execução de Benchmark

**Branch**: `feature-US10-Iniciar_Execucao_de_Benchmark` | **Date**: 2026-07-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/010-iniciar-execucao-benchmark/spec.md`

## Summary

Integrar `HardwareProfile` (app `hardware_profiles`, US-01) ao motor de execução de benchmark já existente (`benchmarks.services.benchmark_executor.BenchmarkExecutor`, feito por Jeferson/Arthur sem SDD). `BenchmarkConfig` ganha uma relação M2M com `HardwareProfile` (limite configurável, padrão 5) e `Execution` ganha uma FK para o perfil usado em cada célula. A execução passa a montar a matriz **modelo × perfil × prompt × N** (hoje só modelo × prompt × N) e, quando há perfis associados, roda estritamente sequencial, disparando cada célula contra um container Ollama restrito por CPU/RAM (reaproveitando/estendendo `execucao_benchmark.services.ExecutorDeContainer`, US-11) em vez de contra o Ollama do host sem restrição. A coleta de métricas já integrada (US-14/US-15, `ollama_metrics`) é preservada sem alteração — a única mudança é *para onde* a chamada HTTP do `OllamaService` aponta.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Django 6.x + Django REST Framework (já em uso), `docker` SDK (já em uso por `execucao_benchmark.services.ExecutorDeContainer`), `ollama` client Python (já em uso por `benchmarks.services.ollama_service.OllamaService`)

**Storage**: SQLite (dev) — 2 migrations novas: `benchmarks.BenchmarkConfig.hardware_profiles` (M2M para `hardware_profiles.HardwareProfile`) e `benchmarks.Execution.hardware_profile` (FK nullable para `hardware_profiles.HardwareProfile`, `on_delete=SET_NULL`, para não quebrar `Execution`s históricas sem perfil)

**Testing**: pytest + pytest-django — novos testes em `Backend/tests/benchmarks/` (matriz com perfis, validação de limite, execução sequencial forçada) e extensão de `Backend/execucao_benchmark/tests.py` (mocks de `docker` SDK para o novo método de container de longa duração)

**Target Platform**: Backend Django local; requer Docker daemon disponível no host (mesma dependência já existente da US-11)

**Project Type**: Web service REST (backend Django)

**Performance Goals**: N/A explícito — a execução é deliberadamente sequencial (decisão de `/speckit-clarify`), não há meta de throughput/paralelismo nesta US

**Constraints**: Sem novas chamadas de rede externas durante a execução — o container Ollama por perfil monta o diretório de modelos do host (somente leitura), reaproveitando modelos já baixados via US-05, sem `ollama pull` durante o benchmark. Execução estritamente sequencial quando há perfis associados (ignora estratégias `PARALLEL_2/4/MAX` do executor existente). Limite de perfis por benchmark configurável via `settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK` (padrão 5).

**Scale/Scope**: Matriz M modelos (≤3, US-05) × P perfis (≤5, configurável) × K prompts × N repetições, processada sequencialmente, uma célula por vez

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Container Ollama por perfil roda localmente, montando modelos já baixados no host; nenhuma chamada externa nova |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Novos testes obrigatórios para matriz com perfis, limite de perfis, sequencialidade forçada e detecção de OOM sem retry |
| III. Logging Estruturado | ✅ PASS | `benchmarks` e `execucao_benchmark` passam a ter loggers JSON estruturados em `config/settings.py` (hoje só `hardware_profiles` tem); eventos de início/fim de célula, troca de perfil e falha por OOM são logados |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS | É o núcleo desta US — conecta o mecanismo de restrição já existente (US-11) ao fluxo real de execução |
| V. Separação Backend/Frontend | ✅ PASS | Apenas API REST; sem frontend nesta US |
| VI. Simplicidade e Entrega Incremental | ⚠️ JUSTIFICAR | Introduz uma abstração nova (container Ollama de longa duração por perfil) — ver Complexity Tracking |

**Resultado**: Uma justificativa necessária (Complexity Tracking abaixo). Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/010-iniciar-execucao-benchmark/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── benchmark-hardware-profiles.md   ← Phase 1
└── tasks.md             ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── config/
│   └── settings.py                 # + MAX_HARDWARE_PROFILES_PER_BENCHMARK; + loggers "benchmarks" e "execucao_benchmark" no LOGGING
├── benchmarks/
│   ├── models/
│   │   ├── benchmark_config.py     # + hardware_profiles = ManyToManyField(HardwareProfile)
│   │   └── execution.py            # + hardware_profile = ForeignKey(HardwareProfile, on_delete=SET_NULL, null=True)
│   ├── migrations/
│   │   └── 000X_hardware_profile_integration.py   # nova migration (M2M + FK)
│   ├── serializers/
│   │   └── benchmark_serializer.py # + campo hardware_profiles (PrimaryKeyRelatedField many=True) + validate_hardware_profiles
│   ├── services/
│   │   ├── configuration_validator.py  # + validate_hardware_profiles(profiles) (min 1, max settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK); chamado em validate_full_benchmark
│   │   └── benchmark_executor.py       # prepare_executions: + dimensão perfil no loop da matriz; execute_all: força sequencial quando há perfis, delega ao ExecutorDeContainer por perfil; _process_task: passa a receber um OllamaService por perfil (client apontado pro container restrito) em vez do client fixo do host; trata OOM sem retry
│   └── views/
│       └── benchmark_viewset.py    # sem mudança de assinatura; resposta de erro nova quando execução é rejeitada por falta de perfil ou Docker indisponível
├── hardware_profiles/
│   └── models.py                    # sem alteração de schema — apenas consumido via FK/M2M
└── execucao_benchmark/
    └── services.py                  # ExecutorDeContainer: + iniciar_servico_restrito(imagem, perfil, portas, volumes) — container de longa duração, sem esperar saída (rodar_container/esperar_e_coletar existentes ficam intactos para o caso de uso one-shot)

Backend/tests/
├── benchmarks/
│   ├── test_benchmark_serializer.py    # (existente ou novo) validação de hardware_profiles: obrigatório, limite de 5
│   └── test_executor.py                # matriz com perfis (M×P×K×N), sequencialidade forçada ignorando strategy, OOM sem retry, persistência do hardware_profile em Execution
└── (execucao_benchmark segue com testes em Backend/execucao_benchmark/tests.py — novo caso para iniciar_servico_restrito, mockando o SDK docker)
```

**Structure Decision**: Todo o trabalho de dados/execução fica dentro do app `benchmarks` já existente (reaproveitando `BenchmarkConfig`, `Execution`, `BenchmarkExecutor`, `ConfigurationValidator`), consumindo `hardware_profiles.HardwareProfile` (US-01, sem alteração) via M2M/FK. A única extensão fora de `benchmarks` é um novo método em `execucao_benchmark.services.ExecutorDeContainer` (US-11) para suportar um container de longa duração — os métodos existentes (`rodar_container`, `esperar_e_coletar`, `executar_tarefa`) não são alterados, preservando o comportamento one-shot já usado/testado. Nenhum app novo é criado.

## Complexity Tracking

> Justificativa exigida pelo Princípio VI (Simplicidade e Entrega Incremental).

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|---------------------------------------|
| Novo método `iniciar_servico_restrito` em `ExecutorDeContainer`, container Ollama de longa duração por perfil (em vez de reaproveitar `rodar_container`/`esperar_e_coletar` como estão) | O mecanismo existente (`rodar_container`) foi desenhado para um container "job" one-shot que roda um comando e espera ele sair (`container.wait()`). Um servidor Ollama restrito por perfil precisa ficar de pé recebendo múltiplas chamadas HTTP (uma por célula daquele perfil) antes de ser encerrado — um padrão de ciclo de vida genuinamente diferente, não uma variação de parâmetro do método existente. | Forçar o padrão one-shot existente (subir/derrubar um container por chamada individual ao Ollama) foi avaliado e rejeitado: exigiria recarregar o modelo do zero a cada única inferência (não só a cada célula), tornando a execução da matriz completa proibitivamente lenta, e sem ganho de isolamento adicional — o isolamento por perfil já é garantido pelos limites de cgroup do próprio container, independente de quantas células ele atende antes de ser encerrado (ver `research.md`, Decisão 1). |
