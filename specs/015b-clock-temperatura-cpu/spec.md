# Feature Specification: Registrar Clock/Temperatura da CPU

**Feature Branch**: `015b-clock-temperatura-cpu`

**Created**: 2026-08-11 (documentação retroativa — implementado antes desta data)

**Status**: Implemented, com a mesma ressalva de integração real da US-15 (ver "⚠️ Gap Conhecido" abaixo) — documentação SDD escrita depois da implementação (feita por Arthur Taveira, sem seguir o processo Spec Kit), a pedido do usuário.

**Input**: User description: "US-15b — Registrar clock/temperatura da CPU. Como sistema, quero registrar clock e/ou temperatura da CPU junto das amostras, para detectar e descartar medições contaminadas por throttling térmico. Critérios de aceitação (Backlog Edge AI PDF, EP-04/US-15b): (1) Clock e/ou temperatura são amostrados junto das métricas de recurso (quando disponível na plataforma); (2) Esses dados são persistidos com as amostras; (3) É possível, na análise, sinalizar amostras suspeitas de throttling."

## ⚠️ Gap Conhecido (herdado da US-15, achado durante a documentação retroativa, 2026-08-11)

`_ler_clock_e_temperatura()` só é chamada de dentro de `_amostrar_docker`/`_amostrar_psutil` — que só são acionadas quando `ResourceSampler._sampling_method` resolve para `docker_stats` ou `psutil_host`. Como documentado em `specs/015-metricas-consumo-recursos/spec.md`, isso **nunca acontece no fluxo real** (sempre resolve para `unavailable`) — logo, **clock e temperatura também nunca são coletados de verdade hoje**, pelo mesmo motivo raiz da US-15. O mecanismo de leitura (`_ler_clock_e_temperatura`) e de detecção de throttling (`_detectar_throttling`) estão implementados e testados isoladamente, mas nunca são exercitados numa execução real de benchmark.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ler clock e temperatura da CPU do host, tolerando plataformas sem suporte (Priority: P1)

O sistema tenta ler a frequência atual da CPU e, quando disponível, a temperatura — sabendo que nem toda plataforma expõe essas informações (ex.: `psutil.sensors_temperatures()` não existe no Windows).

**Why this priority**: É o mecanismo de captura em si — sem ele não há dado nenhum de clock/temperatura pra associar às amostras.

**Independent Test**: Chamar `_ler_clock_e_temperatura()` numa plataforma sem suporte a leitura de temperatura; verificar que retorna `(None, None)` ou parcial, sem lançar exceção.

**Acceptance Scenarios**:

1. **Given** uma plataforma que expõe `psutil.cpu_freq()`, **When** o clock é lido, **Then** `cpu_freq_mhz` é preenchido com o valor atual.
2. **Given** uma plataforma sem suporte a `psutil.sensors_temperatures()` (ex.: Windows), **When** a temperatura é lida, **Then** a função captura o `AttributeError` e retorna `temperature_celsius=None`, sem propagar exceção.

---

### User Story 2 - Persistir clock/temperatura junto das amostras de recurso (Priority: P1)

Quando disponíveis, os valores agregados de clock (média, mínimo) e temperatura (média, máximo) são persistidos junto do mesmo registro de consumo de recursos da US-15 (`ResourceUsageSample`), não numa tabela separada.

**Why this priority**: É o critério de aceite explícito — sem persistência, o dado coletado (quando disponível) se perde.

**Independent Test**: Simular um resultado de amostragem com valores de clock/temperatura; verificar que `registrar_amostragem_recursos` persiste esses campos no `ResourceUsageSample`.

**Acceptance Scenarios**:

1. **Given** um resultado de amostragem com `avg_cpu_freq_mhz`/`min_cpu_freq_mhz`/`avg_temperature_celsius`/`max_temperature_celsius` calculados, **When** a amostragem é registrada, **Then** esses 4 campos são persistidos no `ResourceUsageSample` correspondente.

---

### User Story 3 - Sinalizar amostras suspeitas de throttling térmico (Priority: P2)

O sistema aplica um critério simples e explícito para marcar uma amostra como "suspeita de throttling": queda de clock abaixo de um percentual do máximo nominal, e/ou temperatura acima de um limiar.

**Why this priority**: É o valor de análise da US (permitir descartar medições contaminadas), mas depende das US1/US2 já existirem — sem dado coletado, não há o que sinalizar.

**Independent Test**: Simular `min_cpu_freq_mhz` bem abaixo do clock nominal máximo da CPU; verificar que `throttling_suspected=True` e `throttling_reason` inclui `"queda_de_clock"`.

**Acceptance Scenarios**:

1. **Given** `min_cpu_freq_mhz` menor que 70% do clock máximo nominal da CPU, **When** o throttling é avaliado, **Then** `throttling_suspected=True` e `"queda_de_clock"` está em `throttling_reason`.
2. **Given** `max_temperature_celsius >= 85°C`, **When** o throttling é avaliado, **Then** `throttling_suspected=True` e `"temperatura_alta"` está em `throttling_reason`.
3. **Given** ambos os limiares excedidos ao mesmo tempo, **When** o throttling é avaliado, **Then** `throttling_reason` contém os dois motivos, separados por vírgula.
4. **Given** o clock máximo nominal da CPU não está disponível na plataforma, **When** o throttling é avaliado, **Then** o critério de clock é simplesmente ignorado (sem exceção) — só o critério de temperatura (se disponível) é considerado.

---

### Edge Cases

- Nenhuma amostra de clock/temperatura foi coletada (todas `None`) — ex.: quando `sampling_method="unavailable"` (Gap Conhecido acima): os agregados (`avg_cpu_freq_mhz` etc.) ficam `None`, `throttling_suspected=False` (sem dado, não há como suspeitar de nada), sem exceção.
- Sensores de temperatura retornam múltiplas leituras (múltiplos núcleos/zonas térmicas): usa o valor máximo entre todas as leituras disponíveis como a temperatura "atual" da amostra.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST tentar ler clock e temperatura da CPU a cada amostra, tolerando plataformas sem suporte a uma ou ambas as leituras (sem lançar exceção).
- **FR-002**: O sistema MUST persistir clock/temperatura (média e extremos) junto do mesmo registro de amostragem de recursos da US-15, quando disponíveis.
- **FR-003**: O sistema MUST sinalizar uma amostra como suspeita de throttling térmico quando o clock mínimo observado cai abaixo de 70% do clock máximo nominal da CPU, e/ou a temperatura máxima observada atinge 85°C ou mais.
- **FR-004**: O sistema MUST registrar o(s) motivo(s) específico(s) do throttling suspeito (`"queda_de_clock"`, `"temperatura_alta"`, ou ambos), não só um booleano.

### Key Entities

- **ResourceUsageSample** (mesma entidade da US-15, campos adicionais desta US): `avg_cpu_freq_mhz`, `min_cpu_freq_mhz`, `avg_temperature_celsius`, `max_temperature_celsius`, `throttling_suspected`, `throttling_reason`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 0% de exceções não tratadas em plataformas sem suporte a leitura de clock/temperatura.
- **SC-002**: 100% das amostras com throttling detectável pelos limiares definidos são sinalizadas corretamente (validado por 4 testes dedicados de detecção de throttling).
- **SC-003 (não atingido na configuração atual — ver Gap Conhecido)**: dados reais de clock/temperatura deveriam ser coletados em pelo menos uma execução real; hoje isso não acontece, herdando o mesmo gap de integração da US-15.

## Assumptions

- **Limiares fixos, não configuráveis**: 70% do clock máximo nominal e 85°C são constantes de módulo (`CPU_THROTTLING_CLOCK_RATIO_THRESHOLD`, `CPU_THROTTLING_TEMPERATURE_THRESHOLD_C`), não parametrizáveis por perfil de hardware ou por usuário nesta US.
- **Temperatura usa o valor máximo entre todos os sensores disponíveis**: em máquinas com múltiplos sensores (múltiplos núcleos, GPU, etc.), a leitura de uma amostra individual é o maior valor entre todos — não uma média entre sensores.
- **Depende inteiramente do mesmo mecanismo de resolução de fonte da US-15**: não há um caminho de coleta de clock/temperatura independente do `ResourceSampler` — o Gap Conhecido da US-15 bloqueia também esta US no fluxo real.
