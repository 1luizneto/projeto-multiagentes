# Quickstart: Validar RNF-01/RNF-02

## Pré-requisitos

- Backend rodando (Docker + Ollama disponíveis; `docker_esta_rodando()` retorna `True`).
- Um `BenchmarkConfig` já configurado com ao menos 1 modelo, 1 perfil de hardware e 1 prompt (reaproveita qualquer benchmark de teste já usado em US-10/US-11).
- Migrations aplicadas (`python manage.py migrate`) para os models novos `OrchestratorOverheadSample` e `RunEnvironmentSnapshot`.

## Cenário 1 — Overhead do orquestrador aparece nos resultados (RNF-01)

1. Executar o benchmark: `POST /api/v1/benchmarks/benchmarks/{id}/executar/`.
2. Aguardar conclusão (`GET .../progresso/` até `percentage: 100`).
3. Consultar `GET /api/v1/benchmarks/benchmarks/{id}/resultados/`.
4. **Esperado**: cada item de `cells[]` contém `orchestrator_overhead` com `avg_cpu_percent`, `peak_ram_mb`, `cpu_budget_percent`, `ram_budget_percent` e `threshold_exceeded` (ver contracts/overhead-e-versoes.md).
5. Rodar o mesmo benchmark num perfil de hardware pequeno (ex.: `2cpu-2gb`) e conferir que `cpu_budget_percent`/`ram_budget_percent` ficam abaixo de 5% em condições normais (SC-002) — se o host tiver outra carga pesada rodando, o teste pode acusar falso positivo; repetir num host ocioso.

## Cenário 2 — Versões de ambiente registradas por rodada (RNF-02, parte 1)

1. Após a execução do Cenário 1, consultar `GET .../resultados/` novamente.
2. **Esperado**: bloco `environment` na raiz da resposta com `docker_version`, `ollama_version` (ambos não-nulos em ambiente saudável) e a lista de `models` com `exact_version`.
3. Exportar via `GET .../exportar-resultados/` e conferir que o mesmo bloco `environment` aparece no JSON exportado (FR-007).

## Cenário 3 — Verificação de reprodutibilidade entre duas rodadas (RNF-02, parte 2)

1. Reexecutar o mesmo benchmark (mesma configuração, sem alterar nada): `POST .../executar/` novamente — isso incrementa `current_run_number` (mecanismo já existente da 011c).
2. Consultar `GET /api/v1/benchmarks/benchmarks/{id}/reprodutibilidade/` (sem parâmetros — default compara as duas rodadas mais recentes).
3. **Esperado**: `latency_equivalence.verdict` presente (`"equivalent"` ou `"divergent"`) e `environment_diff.identical: true` (mesma máquina, mesmo Docker/Ollama entre as duas rodadas em sequência).
4. Repetir o cenário após atualizar o Ollama do host (se aplicável) e confirmar que `environment_diff.identical` vira `false`, com a divergência listada em `differences` (FR-011) — e que a comparação continua sendo feita normalmente (essa divergência não bloqueia).
5. Tentar `GET .../reprodutibilidade/?run_a=1&run_b=99` (rodada inexistente) e confirmar resposta `400` com mensagem explicando o motivo (validação de API, sem FR numerado — não confundir com o passo 6).
6. Editar o benchmark (ex.: mudar o `seed` em generation_parameters, ou adicionar/remover um prompt) e reexecutá-lo, gerando uma nova rodada. Consultar `GET .../reprodutibilidade/` entre a rodada anterior e essa nova. **Esperado**: resposta `400` com `config_base_diff` listando o aspecto que mudou, em vez de um veredito de equivalência (FR-013) — nem `latency_equivalence` nem `environment_diff` são computados nesse caso.

## Testes automatizados equivalentes

- `Backend/ollama_metrics/tests.py` (estendido) — unit tests do sampler e do model `OrchestratorOverheadSample`.
- `Backend/tests/benchmarks/test_run_environment_snapshot.py` (novo) — captura, imutabilidade e serialização de `RunEnvironmentSnapshot`, incluindo `generation_parameters_snapshot`.
- `Backend/tests/benchmarks/test_reproducibility_service.py` (novo) — `ReproducibilityService.check()`, incluindo o gate de configuração-base (FR-013), amostra insuficiente e rodada inexistente.
- `Backend/tests/integration/benchmarks/test_reproducibility_endpoint.py` (novo) — o endpoint `reprodutibilidade` fim-a-fim, incluindo os dois casos de `400` (rodada inexistente vs. configuração-base divergente).
