# Feature Specification: Exportar Resultados em JSON

**Feature Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (continuando na branch atual)

**Created**: 2026-08-18

**Status**: Draft

**Input**: User description: "US-19 — Exportar resultados em JSON. Como usuário, quero exportar os resultados em JSON, para integração programática. Critérios de aceite oficiais do backlog (EP-05/US-19): (1) é possível exportar resultados completos em JSON estruturado; (2) o JSON inclui a config usada + as métricas, garantindo reprodutibilidade."

## Clarifications

### Session 2026-08-18

- Q: O JSON exportado deve identificar qual perfil de hardware rodou cada execução (um benchmark pode ter múltiplos perfis associados)? → A: Sim — incluir o perfil de hardware usado em cada execução individual e a lista de perfis associados ao benchmark na seção de config.

### Achados do `/speckit-analyze` (2026-08-18, pós-`/speckit-tasks`)

- **I1/I2 (inconsistência)**: `contracts/exportar-resultados.md` já documentava o corpo de 404 como `{"error": "Benchmark '<uuid>' não encontrado."}`, mas o `tasks.md`/`plan.md` iniciais descreviam a action usando `self.get_object()` (padrão de `resultados`/`progresso`), que produz o corpo padrão do DRF (`{"detail": "Not found."}`) e não permite logar o caso de não encontrado (Constitution, Princípio III). Resolvido padronizando a action nova pelo padrão de `compare()` (US-21): lookup explícito + `except DoesNotExist` + `logger.warning` — ver research.md, Decisão 1 ("Nota (404)") e tasks.md T003/T008.
- **B1 (ambiguidade)**: SC-001 não tinha limite numérico. Resolvido com um limite explícito (5s, até algumas centenas de execuções), marcado como critério qualitativo/não-bloqueante já que não há chamada externa envolvida.
- **C1 (subespecificação)**: FR-003 não mencionava explicitamente que a métrica de qualidade de resposta já calculada (`Execution.metrics`) também é exportada por execução. Resolvido — FR-003 atualizado.
- **D1 (terminologia)**: FR-002 dava a entender que perfis de hardware/metadados do benchmark ficam aninhados dentro do bloco `config`, quando na verdade (research.md, Decisão 3) são seções irmãs no documento. Resolvido — FR-002 reescrito.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Exportar resultados completos de um benchmark (Priority: P1)

Como usuário do framework, quero exportar os resultados de um benchmark já executado num único documento JSON estruturado, contendo tanto a configuração usada quanto todas as métricas coletadas de cada execução, para poder integrar esses dados programaticamente em outras ferramentas (planilhas customizadas, dashboards externos, scripts de análise) e para poder reproduzir/auditar exatamente o que foi testado.

**Why this priority**: É o próprio critério de aceite da US-19 — sem isso a funcionalidade não existe. É a única user story essencial desta US.

**Independent Test**: Pode ser testada de forma independente executando um benchmark até a conclusão (ou parcialmente) e solicitando a exportação — o JSON retornado deve poder ser validado isoladamente (parseável, contém as seções de config e de resultados) sem depender de nenhuma outra funcionalidade nova.

**Acceptance Scenarios**:

1. **Given** um benchmark com todas as execuções concluídas (status `COMPLETED`), **When** o usuário solicita a exportação em JSON, **Then** o sistema retorna um documento JSON estruturado contendo a configuração usada (modelos, prompts, parâmetros de geração, perfis de hardware associados) e, para cada execução, o perfil de hardware usado, a resposta gerada, métricas de latência/throughput, métricas de consumo de recursos (RAM/CPU/clock/temperatura) e status.
2. **Given** um benchmark que já teve execuções persistidas, **When** o JSON exportado é comparado com os dados armazenados no sistema, **Then** todos os valores batem exatamente — nenhum dado é omitido, arredondado incorretamente ou inventado.
3. **Given** um benchmark inexistente (id inválido), **When** o usuário solicita a exportação, **Then** o sistema informa claramente que o benchmark não foi encontrado, sem retornar um JSON parcial ou malformado.
4. **Given** um benchmark que ainda não tem nenhuma execução (recém-criado, nunca rodado), **When** o usuário solicita a exportação, **Then** o sistema retorna a configuração usada e uma lista de resultados vazia, deixando claro que não há execuções ainda — não é tratado como erro.

---

### Edge Cases

- Uma execução que falhou (`FAILED`), foi pulada (`SKIPPED`) ou teve timeout (`TIMEOUT`) deve aparecer no JSON com seu status real e os campos de métrica ausentes/nulos — nunca omitida silenciosamente nem preenchida com valores zerados que sugiram uma medição real.
- Um benchmark parcialmente executado (algumas repetições concluídas, outras ainda pendentes) pode ser exportado a qualquer momento — o JSON reflete o estado atual, sem exigir que o benchmark tenha terminado.
- Um benchmark multimodal deve exportar a resposta de texto gerada normalmente; o conteúdo binário da imagem de entrada não é obrigatório no export de resultados (o objetivo é auditar o que foi medido, não redistribuir os prompts binários).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema DEVE permitir exportar os resultados de qualquer benchmark existente como um único documento JSON estruturado, identificado pelo id do benchmark.
- **FR-002**: O documento exportado DEVE incluir, como seções junto (não necessariamente aninhadas umas nas outras) da configuração usada: modelos testados (nome, tag, versão exata), prompts (rótulo, texto, resposta esperada, tipo), parâmetros de geração, a lista de perfis de hardware associados ao benchmark (nome, vCPUs, RAM) e metadados do benchmark (nome, descrição, número de execuções configurado).
- **FR-003**: O JSON exportado DEVE incluir, para cada execução (repetição) já registrada: modelo, prompt, perfil de hardware usado nessa execução específica, número da tentativa, status, resposta gerada, tempo de resposta, tokens gerados, classificação cold start/warm inference quando aplicável, erro (quando houver), e a métrica de qualidade de resposta já calculada e persistida para aquela execução (tal como está armazenada — a reformulação dessa métrica é escopo da US-22, fora desta US).
- **FR-004**: O JSON exportado DEVE incluir, para cada execução com métricas de latência/throughput coletadas (US-14), os valores brutos e calculados: duração total, duração de carregamento, contagem de tokens de prompt/geração, tokens por segundo e time-to-first-token.
- **FR-005**: O JSON exportado DEVE incluir, para cada execução com métricas de consumo de recursos coletadas (US-15/US-15b), os valores de pico de RAM, CPU% médio, clock médio/mínimo da CPU e temperatura média/máxima, incluindo indício de throttling térmico quando presente.
- **FR-006**: O sistema DEVE permitir a exportação independentemente do benchmark estar totalmente concluído, parcialmente concluído ou recém-criado sem nenhuma execução — refletindo o estado atual dos dados persistidos no momento da exportação.
- **FR-007**: O sistema DEVE rejeitar a exportação de um benchmark inexistente com uma mensagem de erro clara, sem retornar um JSON parcial.
- **FR-008**: O JSON exportado NÃO DEVE conter nenhum dado inventado, estimado ou arredondado de forma que distorça a medição original — todo campo sem dado real disponível DEVE aparecer como ausente/nulo, nunca como zero ou outro valor que sugira uma medição válida.
- **FR-009**: A configuração incluída no JSON exportado DEVE vir do snapshot imutável já persistido do benchmark (quando existir), garantindo que reflita exatamente e com checksum verificável o que foi executado; quando o benchmark ainda não tiver um snapshot persistido, a configuração DEVE ser reconstruída a partir do estado atual dos dados (mesmo comportamento já usado na exportação de configuração da US-09). Em nenhum dos dois casos a operação de exportar resultados DEVE criar ou persistir um novo snapshot como efeito colateral — é uma operação somente leitura.

### Key Entities *(include if feature involves data)*

- **Documento de Exportação (JSON)**: estrutura composta gerada sob demanda — não é uma nova tabela persistida — contendo duas seções: a configuração usada (modelos, prompts, parâmetros) e a lista de resultados (uma entrada por execução/repetição registrada).
- **Execução (Execution)**: entidade já existente; cada repetição individual de um modelo×prompt, com status, resposta gerada e tempo de resposta.
- **Métrica de Latência/Throughput (OllamaMetric)**: entidade já existente, associada a uma execução pelo id; duração, contagem de tokens, tokens/segundo, time-to-first-token.
- **Amostra de Consumo de Recursos (ResourceUsageSample)**: entidade já existente, associada a uma execução pelo id; RAM, CPU%, clock e temperatura observados durante a execução.
- **Perfil de Hardware (HardwareProfile)**: entidade já existente; um benchmark pode ter múltiplos perfis associados, e cada execução individual registra qual perfil foi usado naquela repetição — ambos aparecem no export para reprodutibilidade.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário consegue obter o JSON completo de um benchmark concluído (até algumas centenas de execuções) em até 5 segundos, sem precisar consultar múltiplas telas ou endpoints separadamente. Critério qualitativo, não bloqueante — não há carga externa nem chamada de rede envolvida na montagem do documento (plan.md, Performance Goals: N/A explícito), então nenhuma medição automatizada de tempo é exigida nesta US; validado informalmente durante o quickstart.
- **SC-002**: 100% das execuções persistidas de um benchmark aparecem no JSON exportado, com todas as métricas disponíveis no momento da exportação — nenhuma execução é omitida.
- **SC-003**: O JSON exportado contém informação suficiente (configuração + métricas) para que outra pessoa, lendo apenas o arquivo, entenda exatamente quais modelos/prompts/parâmetros foram usados e quais resultados foram obtidos, sem precisar acessar o sistema original.
- **SC-004**: O arquivo JSON exportado é válido e pode ser lido por ferramentas de análise de dados de uso comum (ex: Python `json`, `pandas.read_json`) sem erros de parsing.

## Assumptions

- A exportação é sob demanda (o usuário solicita explicitamente); não há geração automática de arquivos em disco no servidor nem agendamento.
- O escopo desta US é a exportação de **resultados**, distinta da exportação de **configuração** (já existente, US-09) e da exportação em **CSV** (US-18, ainda não implementada) — o JSON aqui descrito é um documento novo que combina resultados + config, não uma reformatação do que já existe.
- Métricas de qualidade de resposta calculadas hoje (comparação simples texto-a-texto) são incluídas no export tal como estão persistidas; a futura reformulação da avaliação de qualidade via LLM-juiz (US-22) é fora do escopo desta US e não bloqueia sua implementação.
- Conteúdo binário de imagem (prompts multimodais) não é incluído no documento de resultados — apenas a resposta textual gerada e o rótulo/identificação do prompt usado.
- Agregações estatísticas por célula (mediana, IQR, p95 — US-20) ainda não existem no sistema; o export desta US traz os dados brutos por repetição, não agregados.
