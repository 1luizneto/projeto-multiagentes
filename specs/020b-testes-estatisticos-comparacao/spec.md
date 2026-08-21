# Feature Specification: Testes Estatísticos de Comparação entre Benchmarks

**Feature Branch**: `feature-US20a_20b_20c`

**Backlog**: EP-05 / US-20b — Testes estatísticos de comparação

**Created**: 2026-08-20

**Status**: Draft

**Input**: User description: "us20b agora" — backlog: "Como sistema, quero rodar testes estatísticos entre modelos, para sustentar afirmações de superioridade com evidência. Critérios de aceitação: comparações de latência usam teste não-paramétrico (ex.: Mann-Whitney U); é reportado tamanho de efeito além do p-valor; diferenças são apresentadas em termos práticos (ex.: '1.8× mais rápido na mediana')."

**Relação com implementação existente**: `BenchmarkComparisonService._compare_performance()` (US-21) já compara latência entre dois benchmarks lado a lado, mas hoje só compara **médias e p95 brutos** (`favorable: "a"/"b"/"tie"` decidido por comparação numérica direta) — sem nenhum teste estatístico, sem p-valor, sem tamanho de efeito. Esta spec substitui essa comparação ingênua por um teste não-paramétrico de verdade, mantendo a estrutura de resposta (`metrics.performance`) já existente e consumida pela US-21.

**Escopo desta implementação**: backend apenas. Nenhuma tela nova — a forma como o frontend eventualmente exibe p-valor/tamanho de efeito/mensagem prática fica fora desta entrega.

**Escopo dentro do teste estatístico**: aplica-se apenas à comparação de **latência** entre os dois benchmarks (é o que o critério de aceite do backlog pede). Throughput, recursos (RAM/CPU/temperatura) e qualidade continuam comparados como hoje (`favorable` por comparação direta), sem teste estatístico — fora de escopo.

## Clarifications

### Session 2026-08-20

- Q: Quando a diferença de latência não for estatisticamente significativa, o campo `favorable` já existente deve virar "tie", ou continua como está (numérico bruto), com a significância só num campo novo à parte? → A: `favorable` continua exatamente como hoje (numérico bruto, sem gate por significância) — o resultado do teste estatístico (estatística, p-valor, tamanho de efeito, mensagem em termos práticos) é um campo novo e aditivo, não substitui nem altera `favorable`. A responsabilidade de combinar "quem tem o valor menor" com "isso é estatisticamente significativo?" fica do lado de quem consome a resposta (ex.: futura tela de frontend), não da API decidir por eles.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Saber se a diferença de latência é estatisticamente significativa (Priority: P1)

Como responsável por decidir qual de dois modelos/configurações usar, ao comparar dois benchmarks eu quero saber se a diferença de latência observada entre eles é estatisticamente significativa — não só qual dos dois teve a média ou o p95 menor — para não tirar conclusões de uma diferença que pode ser só ruído.

**Why this priority**: É o núcleo da US — sem um teste de significância de verdade, a comparação continua sendo "qual número é menor", que é exatamente o problema que o backlog descreve (afirmações de superioridade sem evidência).

**Independent Test**: Pode ser testado isoladamente comparando dois benchmarks com amostras de latência claramente diferentes (ex.: um bem mais lento que o outro, de forma consistente) e verificando que a resposta de comparação inclui um resultado de teste estatístico (estatística do teste e p-valor) além dos números brutos já existentes.

**Acceptance Scenarios**:

1. **Given** dois benchmarks com execuções completas e warm suficientes, com latências claramente diferentes entre si, **When** a comparação é solicitada, **Then** a resposta inclui o resultado de um teste estatístico não-paramétrico (ex.: Mann-Whitney U) comparando as duas amostras de latência, com sua estatística e p-valor.
2. **Given** dois benchmarks com amostras de latência muito parecidas (mesma distribuição, sem diferença real), **When** a comparação é solicitada, **Then** o teste estatístico reporta um p-valor alto (não significativo), evitando que o sistema aponte um "vencedor" com base em ruído.
3. **Given** um dos dois benchmarks sem amostra warm suficiente (regra já existente, US-21/US-13b), **When** a comparação é solicitada, **Then** o teste estatístico não é executado com dado inválido — o resultado é sinalizado como indisponível, do mesmo jeito que a comparação de latência bruta já se comporta hoje nesse cenário.

---

### User Story 2 - Ver o tamanho do efeito, não só se é significativo (Priority: P2)

Como responsável por decidir entre dois modelos/configurações, eu quero ver o tamanho do efeito da diferença de latência (o quanto ela importa na prática), além de saber se é estatisticamente significativa, porque uma diferença pode ser estatisticamente significativa e mesmo assim pequena demais pra importar na decisão.

**Why this priority**: Complementa a US1 — sem tamanho de efeito, um p-valor baixo sozinho pode enganar (diferença estatisticamente real, mas irrelevante na prática), especialmente com amostras grandes.

**Independent Test**: Pode ser testado isoladamente verificando que a resposta de comparação inclui uma medida de tamanho de efeito junto do p-valor, e que essa medida distingue uma diferença grande de uma diferença pequena entre duas amostras com o mesmo nível de significância.

**Acceptance Scenarios**:

1. **Given** um teste estatístico executado entre as latências de dois benchmarks, **When** o resultado é reportado, **Then** ele inclui uma medida de tamanho de efeito além do p-valor.

---

### User Story 3 - Ver a diferença em termos práticos, não só números estatísticos (Priority: P3)

Como responsável por analisar a comparação, eu quero ver a diferença de latência resumida numa frase em termos práticos (ex.: "1.8× mais rápido na mediana"), para entender o resultado sem precisar interpretar p-valor e tamanho de efeito por conta própria.

**Why this priority**: Melhora a comunicação do resultado das User Stories 1 e 2, mas o sistema já fica correto e útil sem isso — os números estatísticos por si só já sustentam a afirmação de superioridade que o backlog pede.

**Independent Test**: Pode ser testado isoladamente verificando que, quando a diferença é estatisticamente significativa, a resposta inclui uma descrição em termos práticos (razão entre medianas ou equivalente) além dos números estatísticos.

**Acceptance Scenarios**:

1. **Given** uma diferença de latência estatisticamente significativa entre dois benchmarks, **When** o resultado é reportado, **Then** a resposta inclui uma descrição em termos práticos da diferença (ex.: quantas vezes mais rápido/lento, na mediana).
2. **Given** uma diferença de latência não significativa, **When** o resultado é reportado, **Then** a resposta não afirma superioridade prática nenhuma — só indica que não há diferença detectável.

### Edge Cases

- O que acontece se uma das amostras (ou as duas) tiver menos de 2 execuções warm válidas? → O teste estatístico não é executado (amostra pequena demais pra um teste ter sentido); o resultado é sinalizado como indisponível, igual ao comportamento já existente para "amostra warm insuficiente".
- O que acontece se as duas amostras forem idênticas (mesmos valores exatos)? → O teste ainda roda; é esperado um p-valor alto (sem diferença detectável) e tamanho de efeito próximo de zero — não é um erro.
- O que acontece se um benchmark tiver só 1 modelo/perfil/prompt e o outro tiver vários (células diferentes)? → Fora de escopo desta spec: a comparação continua operando sobre a mesma granularidade que `_compare_performance()` já usa hoje (todas as execuções warm do benchmark, sem separar por célula) — ver Assumptions.
- O que acontece com throughput, recursos e qualidade? → Continuam comparados como hoje (`favorable` por valor bruto), sem teste estatístico — fora de escopo (backlog só pede isso pra latência).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST executar um teste estatístico não-paramétrico (ex.: Mann-Whitney U) comparando as amostras de latência warm dos dois benchmarks, ao gerar uma comparação entre eles.
- **FR-002**: O sistema MUST reportar a estatística do teste e o p-valor resultante na resposta de comparação.
- **FR-003**: O sistema MUST reportar uma medida de tamanho de efeito junto do p-valor, não apenas o p-valor isolado.
- **FR-004**: O sistema MUST apresentar a diferença de latência em termos práticos (ex.: razão entre medianas, "1.8× mais rápido") quando a diferença for estatisticamente significativa.
- **FR-005**: A descrição em termos práticos (US3) MUST NOT afirmar superioridade prática entre os dois lados quando a diferença não for estatisticamente significativa — o resultado deve deixar isso explícito (ex.: "sem diferença detectável"), não apenas omitir a informação. Esta regra se aplica só à descrição em termos práticos, não ao campo `favorable` já existente (ver FR-007 e Clarifications).
- **FR-006**: O sistema MUST NOT executar o teste estatístico quando um dos dois lados não tiver amostra warm suficiente (mesma regra já aplicada à comparação de latência bruta existente, US-21/US-13b) — o resultado é sinalizado como indisponível nesse caso.
- **FR-007**: O sistema MUST manter os campos de comparação de latência já existentes (`latency_seconds_mean`, `latency_seconds_p95`, com seus valores brutos e `favorable`) exatamente como se comportam hoje — o resultado do teste estatístico é um campo novo e aditivo; NÃO altera nem substitui o cálculo de `favorable` (decisão registrada em Clarifications).

### Key Entities

- **Resultado de Teste Estatístico**: representa a saída da comparação estatística entre as amostras de latência de dois benchmarks — estatística do teste, p-valor, tamanho de efeito, significância (booleano ou nível), e a descrição em termos práticos quando aplicável. Não é persistido — calculado sob demanda, mesmo padrão das demais métricas de `BenchmarkComparisonService` (US-21).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das comparações entre benchmarks com amostra warm suficiente dos dois lados incluem um resultado de teste estatístico (estatística, p-valor, tamanho de efeito) para latência.
- **SC-002**: Um usuário consegue distinguir, sem calcular nada manualmente, se uma diferença de latência observada é estatisticamente significativa ou pode ser só ruído.
- **SC-003**: Quando a diferença é significativa, o usuário consegue entender a magnitude prática (ex.: "quantas vezes mais rápido") sem precisar interpretar p-valor/tamanho de efeito por conta própria.
- **SC-004**: 100% das comparações com amostra warm insuficiente de algum dos lados sinalizam claramente que o teste estatístico não pôde ser feito, sem apresentar um resultado enganoso.

## Assumptions

- O teste estatístico opera na mesma granularidade que `_compare_performance()` já usa hoje: todas as execuções warm do benchmark inteiro, sem separar por célula (modelo × perfil × prompt) — comparar "modelo A vs. modelo B" dentro de benchmarks com múltiplas células fica para uma iteração futura, não é reaberto aqui (mesma linha de raciocínio já usada para adiar a interação entre US-20a e US-21).
- Um nível de significância convencional (ex.: p < 0.05) é usado para decidir se a diferença é "significativa" nas User Stories 2 e 3 — o backlog não especifica um valor, e este é o padrão da área.
- A escolha exata de como implementar o teste não-paramétrico (biblioteca externa vs. implementação própria) é uma decisão técnica, não de produto — fica para o plano de implementação (`/speckit-plan`).
- Métricas de throughput, recursos e qualidade continuam usando a comparação direta já existente (`favorable`), sem teste estatístico — o backlog só pede isso para latência.
