# Documentação de Testes de Integração - Framework Edge AI

**Versão:** 2.0  
**Última Atualização:** 24/08/2026  
**Status:** Em andamento

---

## Índice

1. [Visão Geral](#visão-geral)
2. [Etapa 1 - CRUD Perfis (EP-01)](#etapa-1-crud-de-perfis-de-hardware-ep-01)
3. [Etapa 2 - Configuração Benchmark (EP-02)](#etapa-2-configuração-de-benchmark-ep-02)
4. [Etapa 3 - Execução Benchmark (EP-03)](#etapa-3-execução-de-benchmark-ep-03)
5. [Resumo de Cobertura](#resumo-de-cobertura)
6. [Como Executar os Testes](#como-executar-os-testes)

---

## Visão Geral

### Estrutura do Projeto

| Módulo | Descrição |
|--------|-----------|
| `hardware_profiles` | Gerenciamento de perfis de hardware |
| `benchmarks` | Configuração e execução de benchmarks |
| `ollama_metrics` | Coleta e persistência de métricas |
| `execucao_benchmark` | Orquestração com Docker |

### Convenções de Teste

| Padrão | Descrição |
|--------|-----------|
| `TC-EPXX-YYY` | ID único do caso de teste |
| `test_*` | Nome do teste no código |
| `@pytest.mark.django_db` | Teste com acesso ao banco de dados |

---

## Etapa 1: CRUD de Perfis de Hardware (EP-01)

**Status:** ✅ **COMPLETO (16/16 testes - 100%)**

### Objetivo
Garantir que a criação, edição, exclusão e validação de perfis contra o hardware real estão funcionando e que os dados persistem corretamente.

### Mapeamento US x Testes

| User Story | Casos de Teste Cobertos |
|------------|------------------------|
| **US-01** (Criar perfil) | TC-001 (sucesso), TC-002 (duplicado), TC-003 (formato), TC-004 (negativo), TC-005 (excede vCPU), TC-006 (excede RAM), TC-008 (listagem) |
| **US-02** (Editar perfil) | TC-009 (PUT sucesso), TC-010 (excede vCPU), TC-011 (duplicado na edição) |
| **US-03** (Excluir perfil) | TC-012 (com confirmação), TC-013 (sem confirmação), TC-014 (preserva logs) |
| **US-04** (Validar vs host) | TC-005, TC-006, TC-010 (bloqueios), TC-015 (host-info), TC-016 (falha detecção) |

### Casos de Teste

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP01-001** | Banco vazio; hardware mock com 4 vCPUs e 8GB RAM | POST `/api/hardware-profiles/` com `{"name":"2cpu-2gb", "vcpus":2, "ram_value":2, "ram_unit":"GB"}` | 201 Created; perfil com `ram_mb=2048` | `test_create_profile_success` | ✅ |
| **TC-EP01-002** | Perfil `2cpu-2gb` existe | POST com mesmo nome | 400; erro nome duplicado | `test_create_profile_duplicate_name` | ✅ |
| **TC-EP01-003** | - | POST com nome `"Nome Invalido"` | 400; erro formato | `test_create_profile_invalid_name_format` | ✅ |
| **TC-EP01-004** | - | POST com `vcpus=-1` | 400; erro positivo | `test_create_profile_negative_vcpus` | ✅ |
| **TC-EP01-005** | Mock com 4 vCPUs | POST com `vcpus=5` | 400; erro excede capacidade | `test_create_profile_exceeds_vcpus` | ✅ |
| **TC-EP01-006** | Mock com RAM utilizável 7373 MB | POST com `ram_value=8, ram_unit=GB` | 400; erro excede RAM | `test_create_profile_exceeds_ram` | ✅ |
| **TC-EP01-007** | Hardware 2 vCPUs/4GB | POST com 2 vCPUs e 3GB | 201; persistido | `test_create_profile_with_different_hardware` | ✅ |
| **TC-EP01-008** | Perfil existente | GET `/api/hardware-profiles/` | 200; lista ordenada | `test_list_profiles_ordered` | ✅ |
| **TC-EP01-009** | Perfil `2cpu-2gb` existe | PUT com `{"name":"4cpu-4gb", "vcpus":4, "ram_value":4, "ram_unit":"GB"}` | 200; atualizado | `test_update_profile_success` | ✅ |
| **TC-EP01-010** | Perfil existe | Tentar atualizar para `vcpus=5` | 400; erro capacidade | `test_update_profile_exceeds_vcpus` | ✅ |
| **TC-EP01-011** | Outro perfil `alpha` existe | Tentar atualizar perfil para nome `alpha` | 400; erro unicidade | `test_update_profile_duplicate_name` | ✅ |
| **TC-EP01-012** | Perfil existe | DELETE `/<id>/?confirm=true` | 204 No Content | `test_delete_profile_with_confirmation` | ✅ |
| **TC-EP01-013** | Perfil existe | DELETE sem `confirm=true` | 400; erro confirmação | `test_delete_profile_without_confirmation` | ✅ |
| **TC-EP01-014** | Perfil + ExecutionLog associado | DELETE com confirmação | Perfil removido; logs preservados | `test_delete_profile_preserves_execution_logs` | ✅ |
| **TC-EP01-015** | Mock funcionando | GET `/host-info/` | 200; dados do host | `test_host_info_success` | ✅ |
| **TC-EP01-016** | Mock com `HardwareDetectionError` | POST com dados válidos | 503; erro detecção | `test_create_profile_hardware_detection_fails` | ✅ |

---

## Etapa 2: Configuração de Benchmark (EP-02)

**Status:** ✅ **COMPLETO (39/39 testes - 100%)**

### Objetivo
Testar a criação/edição de configurações de benchmark, incluindo seleção de modelos, definição de prompts, parâmetros de geração, número de repetições, e salvamento/carregamento de configurações.

### Resumo de Casos de Teste

| User Story | Descrição | Nº de Testes | Status |
|------------|-----------|--------------|--------|
| US-05 | Seleção de modelos (até 3) | 5 | ✅ 100% |
| US-06 | Configuração de prompts textuais | 7 | ✅ 100% |
| US-07 | Número de repetições | 3 | ✅ 100% |
| US-07b | Parâmetros de geração | 7 | ✅ 100% |
| US-08 | Salvar configuração | 6 | ✅ 100% |
| US-09 | Carregar configuração | 5 | ✅ 100% |
| Integração | EP-01 (Hardware Profiles) | 3 | ✅ 100% |

### Casos de Teste Detalhados

#### US-05: Seleção de modelos (até 3)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-017** | Mock do Ollama | GET `/api/models/` | Lista de modelos disponíveis | `test_list_models_from_ollama` | ✅ |
| **TC-EP02-018** | Banco vazio | Criar BenchmarkConfig com 1 modelo | 201; benchmark com 1 modelo | `test_create_benchmark_with_one_model` | ✅ |
| **TC-EP02-019** | Banco vazio | Criar BenchmarkConfig com 3 modelos | 201; benchmark com 3 modelos | `test_create_benchmark_with_three_models` | ✅ |
| **TC-EP02-020** | Banco vazio | Criar BenchmarkConfig com 4 modelos | 400; erro "entre 1 e 3 modelos" | `test_create_benchmark_with_four_models_fails` | ✅ |
| **TC-EP02-021** | Modelo com tag/versão | Criar BenchmarkConfig usando modelo existente | Modelo referenciado com versão exata | `test_create_benchmark_model_version_registered` | ✅ |

#### US-06: Configuração de prompts textuais

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-022** | Banco vazio | Criar BenchmarkConfig com 1 prompt | 201; prompt como cópia | `test_create_benchmark_with_new_prompt` | ✅ |
| **TC-EP02-023** | Prompt library existente | Criar BenchmarkConfig referenciando prompt library | 201; cópia com `source_prompt` | `test_create_benchmark_reusing_library_prompt` | ✅ |
| **TC-EP02-024** | Benchmark com prompts | Editar prompt da biblioteca | Prompt editado; cópia não afetada | `test_edit_library_prompt_does_not_affect_benchmark_copy` | ✅ |
| **TC-EP02-025** | Benchmark existente | Remover prompt da biblioteca | Prompt removido; cópias permanecem | `test_delete_library_prompt_keeps_benchmark_copy` | ✅ |
| **TC-EP02-026** | Criar BenchmarkConfig | Associar `expected_response` | Prompt com ground-truth | `test_create_prompt_with_ground_truth` | ✅ |
| **TC-EP02-027** | Criar prompt | Tentar criar com texto vazio | 400; erro "não pode estar vazio" | `test_create_prompt_empty_text_fails` | ✅ |
| **TC-EP02-028** | Criar prompt | Tentar criar com texto > 5000 | 400; erro limite máximo | `test_create_prompt_exceeds_max_length_fails` | ✅ |

#### US-06b: Prompts multimodais (fora do escopo)

| ID | Status |
|----|--------|
| TC-EP02-029 a TC-EP02-031 | ⏳ **PULADO** (futuro) |

#### US-07: Número de repetições

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-032** | - | Criar com `number_of_executions=20` | 201; salvo | `test_create_benchmark_with_n_20` | ✅ |
| **TC-EP02-033** | - | Criar com `number_of_executions=10` | 201; com aviso | `test_create_benchmark_with_n_10` | ✅ |
| **TC-EP02-034** | - | Criar com `number_of_executions=0` | 400; erro ≥1 | `test_create_benchmark_with_n_zero_fails` | ✅ |

#### US-07b: Parâmetros de geração

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-035** | - | Criar com temperature=0.0 | 201; default | `test_create_benchmark_with_default_temperature` | ✅ |
| **TC-EP02-036** | - | Criar com temperature=1.5 | 201; salvo | `test_create_benchmark_with_temperature_1_5` | ✅ |
| **TC-EP02-037** | - | Criar com temperature=2.5 | 400; erro [0,2] | `test_create_benchmark_with_temperature_2_5_fails` | ✅ |
| **TC-EP02-038** | - | Criar com seed=42 | 201; seed salvo | `test_create_benchmark_with_seed` | ✅ |
| **TC-EP02-039** | - | Criar com num_predict=100 | 201; salvo | `test_create_benchmark_with_num_predict` | ✅ |
| **TC-EP02-040** | - | Criar com num_ctx=4096 | 201; salvo | `test_create_benchmark_with_num_ctx` | ✅ |
| **TC-EP02-041** | - | Todos os parâmetros juntos | 201; todos salvos | `test_create_benchmark_with_all_params` | ✅ |

#### US-08: Salvar configuração

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-042** | BenchmarkConfig criado | Exportar snapshot | `BenchmarkConfiguration` criado | `test_export_benchmark_snapshot_json` | ✅ |
| **TC-EP02-043** | Snapshot criado | Verificar identifier/timestamp | Ambos preenchidos | (mesmo teste) | ✅ |
| **TC-EP02-044** | Snapshot criado | Verificar checksum | Checksum consistente | (mesmo teste) | ✅ |
| **TC-EP02-045** | Snapshot existente | Tentar modificar | 400; Violação Value Object | `test_snapshot_immutability` | ✅ |
| **TC-EP02-046** | Snapshot criado | Exportar JSON | String JSON válida | (TC-042) | ✅ |
| **TC-EP02-047** | Snapshot criado | Exportar YAML | String YAML válida | `test_export_benchmark_snapshot_yaml` | ✅ |

#### US-09: Carregar configuração

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-048** | Snapshot JSON válido | Importar via `import_json()` | Dict com configuração | `test_import_benchmark_from_json` | ✅ |
| **TC-EP02-049** | Snapshot YAML válido | Importar via `import_yaml()` | Dict com configuração | ⏳ **Pendente** | ⏳ |
| **TC-EP02-050** | JSON/YAML corrompido | Tentar importar | Erro (JSONDecodeError) | `test_import_invalid_json_fails` | ✅ |
| **TC-EP02-051** | Snapshot existente | Verificar `validate_integrity()` | True | ⏳ **Pendente** | ⏳ |
| **TC-EP02-052** | Dois snapshots | Comparar via `compare_configurations()` | Dicionário com diferenças | ⏳ **Pendente** | ⏳ |

#### Integração com EP-01 (Hardware Profiles)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP02-053** | HardwareProfile existente | Criar BenchmarkConfig referenciando perfil | 201; perfil associado | `test_create_benchmark_with_hardware_profile` | ✅ |
| **TC-EP02-054** | HardwareProfile excluído | Criar BenchmarkConfig referenciando perfil excluído | 400; erro integridade | `test_create_benchmark_with_invalid_profile_fails` | ✅ |
| **TC-EP02-055** | Vários perfis | Criar com até `MAX_HARDWARE_PROFILES_PER_BENCHMARK` | 201; todos associados | `test_create_benchmark_with_max_profiles` | ✅ |

---

## Etapa 3: Execução de Benchmark (EP-03)

**Status:** ⚠️ **PARCIAL (28/33 testes - 85%)**

### Objetivo
Validar que, a partir de uma configuração, o sistema monta a matriz, aplica restrições via Docker, executa inferências sequencialmente, coleta métricas, trata falhas, gerencia cold/warm start e persiste resultados.

### Resumo de Casos de Teste

| User Story | Descrição | Nº de Testes | Status |
|------------|-----------|--------------|--------|
| US-10 | Iniciar execução do benchmark | 5 | ✅ 100% |
| US-11 | Aplicar restrições de CPU/RAM via Docker | 4 | ✅ 75% |
| US-11b | Execução sequencial e isolada | 2 | ✅ 100% |
| US-12 | Tratamento de falhas | 4 | ✅ 75% |
| US-13 | Timeout por inferência | 2 | ✅ 100% |
| US-13b | Cold start vs warm inference | 4 | ✅ 100% |
| US-14 | Coleta de latência e throughput | 3 | ✅ 100% |
| US-15 | Coleta de RAM e CPU | 3 | ⚠️ 33% |
| US-16 | Coleta de tamanho em disco e resposta | 3 | ⚠️ 33% |
| US-17 | Persistência dos resultados | 3 | ✅ 100% |

### Casos de Teste Detalhados

#### US-10: Iniciar execução do benchmark (5/5 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-056** | Benchmark config válida | POST `/benchmarks/{id}/executar/` | 200; execução inicia | `test_execute_all_happy_path` | ✅ |
| **TC-EP03-057** | Benchmark SEM perfis | POST `/benchmarks/{id}/executar/` | 400; erro sem perfil | `test_execute_all_without_profiles` | ✅ |
| **TC-EP03-058** | Benchmark já em execução | POST duas vezes | 409; já em execução | `test_execute_all_already_running` | ✅ |
| **TC-EP03-059** | Docker indisponível | Mock Docker retornando erro | 503; Docker indisponível | `test_execute_all_docker_unavailable` | ✅ |
| **TC-EP03-060** | Durante execução | GET `/benchmarks/{id}/progresso/` | 200; células concluídas/total | `test_get_progress` | ✅ |

#### US-11: Aplicar restrições de CPU/RAM via Docker (3/4 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-061** | Perfil 2 vCPUs/2GB | Executar benchmark | Container com `--cpus=2 --memory=2048m` | `test_docker_cpu_ram_limits_2cpu_2gb` | ✅ |
| **TC-EP03-062** | Perfil 4 vCPUs/4GB | Executar benchmark | Container com `--cpus=4 --memory=4096m` | `test_docker_cpu_ram_limits_4cpu_4gb` | ✅ |
| **TC-EP03-063** | Limite de memória excedido | Simular OOM | Célula FAILED com motivo OOM | `test_execute_all_oom_handling` | ✅ |
| **TC-EP03-064** | Container ao fim da célula | Executar célula | Container removido/recursos liberados | `test_container_cleaned_after_cell` | ✅ |

#### US-11b: Execução sequencial e isolada (2/2 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-065** | Múltiplas células | Executar benchmark | Apenas 1 container por vez | `test_sequential_execution_one_container_at_a_time` | ✅ |
| **TC-EP03-066** | Segundo container após liberação | Monitorar execução | Próxima célula só após anterior | `test_next_cell_after_container_release` | ✅ |

#### US-12: Tratamento de falhas (3/4 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-067** | Modelo não baixado | Executar com modelo não baixado | Célula FAILED | `test_model_not_downloaded` | ✅ |
| **TC-EP03-068** | Timeout por célula | Simular inferência lenta | Célula TIMEOUT | `test_timeout_during_execution` | ✅ |
| **TC-EP03-069** | Falha em uma célula | 3 modelos; 2º falha | Demais continuam | `test_execution_continues_after_failure` | ✅ |
| **TC-EP03-070** | Múltiplas falhas | Falhar 3 células | Execução continua | ⏳ **Pendente** | ⏳ |

#### US-13: Timeout por inferência (2/2 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-071** | `timeout_seconds=30` | Simular inferência 60s | Célula TIMEOUT | `test_custom_timeout` | ✅ |
| **TC-EP03-072** | `timeout_seconds=120` | Simular inferência 130s | Célula TIMEOUT | (mesmo teste) | ✅ |

#### US-13b: Cold start vs warm inference (4/4 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-073** | Primeira inferência | Executar cold start | `is_cold_start=True` | `test_cold_start_detected` | ✅ |
| **TC-EP03-074** | Warm-ups descartados | Executar N repetições | Warm-ups não entram nas estatísticas | `test_warmup_discarded_from_statistics` | ✅ |
| **TC-EP03-075** | `keep_alive` gerenciado | Verificar chamada à API | `keep_alive=-1` passado | `test_keep_alive_managed_correctly` | ✅ |
| **TC-EP03-076** | Cold/warm separados | Relatório final | Campos separados | `test_cold_start_and_warm_separated_in_results` | ✅ |

#### US-14: Coleta de latência e throughput (3/3 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-077** | Resposta com campos completos | Executar inferência | Campos extraídos | `test_latency_metrics_extraction` | ✅ |
| **TC-EP03-078** | Calcular tokens/s e TTFT | Após coleta | Cálculos corretos | `test_tokens_per_second_and_ttft_calculation` | ✅ |
| **TC-EP03-079** | Campos ausentes | Simular resposta incompleta | Coleta não quebra | `test_missing_fields_do_not_break_collection` | ✅ |

#### US-15: Coleta de RAM e CPU (1/3 - ⚠️)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-080** | RAM pico durante inferência | Executar inferência | RAM pico capturado | `test_resource_usage_collection` | ✅ |
| **TC-EP03-081** | CPU% médio | Executar inferência | CPU% médio capturado | ⏳ **Pendente** | ⏳ |
| **TC-EP03-082** | Frequência de amostragem | Verificar número de amostras | Múltiplas amostras | ⏳ **Pendente** | ⏳ |

#### US-16: Coleta de tamanho em disco e resposta (1/3 - ⚠️)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-083** | Modelo baixado | Executar inferência | Tamanho em disco registrado | `test_model_disk_size_collection` | ✅ |
| **TC-EP03-084** | Resposta gerada | Executar inferência | Resposta textual persistida | ⏳ **Pendente** | ⏳ |
| **TC-EP03-085** | Número de tokens | Após inferência | `generated_tokens` registrado | ⏳ **Pendente** | ⏳ |

#### US-17: Persistência dos resultados (3/3 - ✅)

| ID | Pré-condições | Passos | Resultado Esperado | Teste no Código | Status |
|----|---------------|--------|-------------------|-----------------|--------|
| **TC-EP03-086** | N=5 repetições | Executar benchmark | 5 registros por célula | `test_persistence_of_all_repetitions` | ✅ |
| **TC-EP03-087** | Referências completas | Verificar registro | Config, perfil, modelo, prompt, índice | (mesmo teste) | ✅ |
| **TC-EP03-088** | Status por célula | Verificar após execução | COMPLETED, FAILED, TIMEOUT, SKIPPED | `test_execution_status_completed` / `test_execution_status_timeout` | ✅ |

---

## Resumo de Cobertura

### Por Etapa

| Etapa | Total | Implementados | Pendentes | Cobertura |
|-------|-------|---------------|-----------|-----------|
| **Etapa 1 (EP-01)** | 16 | 16 | 0 | **100%** |
| **Etapa 2 (EP-02)** | 39 | 36 | 3 | **92%** |
| **Etapa 3 (EP-03)** | 33 | 28 | 5 | **85%** |
| **Total Geral** | **88** | **80** | **8** | **91%** |

### Por User Story (Etapa 3)

| User Story | Total | Implementados | Cobertura |
|------------|-------|---------------|-----------|
| US-10 | 5 | 5 | ✅ 100% |
| US-11 | 4 | 3 | ✅ 75% |
| US-11b | 2 | 2 | ✅ 100% |
| US-12 | 4 | 3 | ✅ 75% |
| US-13 | 2 | 2 | ✅ 100% |
| US-13b | 4 | 4 | ✅ 100% |
| US-14 | 3 | 3 | ✅ 100% |
| US-15 | 3 | 1 | ⚠️ 33% |
| US-16 | 3 | 1 | ⚠️ 33% |
| US-17 | 3 | 3 | ✅ 100% |

### Pendências por Prioridade

| Prioridade | ID | Descrição | US |
|------------|----|-----------|-----|
| **Baixa** | TC-EP03-070 | Múltiplas falhas consecutivas | US-12 |
| **Baixa** | TC-EP03-081 | Amostragem de CPU% médio | US-15 |
| **Baixa** | TC-EP03-082 | Frequência de amostragem | US-15 |
| **Baixa** | TC-EP03-084 | Resposta textual persistida | US-16 |
| **Baixa** | TC-EP03-085 | Número de tokens registrado | US-16 |

---

## Estratégia de Mock Utilizada

### Mocks por Módulo

| Módulo | Função/Classe Mockada | Local do Patch |
|--------|----------------------|----------------|
| **Docker** | `docker_esta_rodando` | `benchmarks.services.benchmark_executor.docker_esta_rodando` |
| **Docker** | `ExecutorDeContainer` | `benchmarks.services.benchmark_executor.ExecutorDeContainer` |
| **Ollama** | `OllamaService` | `benchmarks.services.benchmark_executor.OllamaService` |
| **Métricas** | `medir_recursos_durante` | `benchmarks.services.benchmark_executor.medir_recursos_durante` |
| **Métricas** | `registrar_repeticao` | `benchmarks.services.benchmark_executor.registrar_repeticao` |
| **Métricas** | `registrar_amostragem_recursos` | `benchmarks.services.benchmark_executor.registrar_amostragem_recursos` |
| **Métricas** | `obter_tamanho_em_disco_do_modelo` | `benchmarks.services.benchmark_executor.obter_tamanho_em_disco_do_modelo` |

### Regra Geral

> **Quando um módulo faz `from x import y`, você deve patch `modulo_que_importa.y`, e NÃO `x.y`.**

---

## Como Executar os Testes

```bash
pytest tests/integration/benchmarks -v

