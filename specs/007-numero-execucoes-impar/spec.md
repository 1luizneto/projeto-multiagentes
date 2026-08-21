# Feature Specification: Número Ímpar de Execuções por Benchmark

**Feature Branch**: `feature-extra-Validar_Numero_Impar_Execucoes_Benchmark`

**Backlog**: EP-02 / US-07 — Definir número de execuções (refinamento de regra já existente, não é uma US nova)

**Created**: 2026-08-19

**Status**: Draft

**Input**: User description: "Atualizar número de execuções dos testes de benchmark para valores ímpares. Contexto e Motivação (o porquê): Para garantir a confiabilidade dos dados coletados durante os testes de benchmark, precisamos lidar com as variações naturais de processamento da máquina. A recomendação é que cada teste seja executado múltiplas vezes (pelo menos 5) e, obrigatoriamente, em números ímpares. A exigência por números ímpares serve para gerar uma base estatisticamente significativa e evitar cenários de 'empate' ou divisão perfeita quando formos realizar testes de hipótese ou votações (como a comparação de qual modelo se saiu melhor). Isso nos dá um fator de desempate natural e garante que a média final — ou a demonstração da variância através de gráficos como o boxplot — realmente represente o comportamento padrão da inteligência artificial."

**Relação com a US-07 original**: o critério de aceite do backlog para US-07 previa apenas um *aviso* para valores abaixo do mínimo recomendado ("Valores menores que um mínimo recomendado exibem aviso (não impedem, mas alertam sobre perda de rigor)"), com default ≥ 20. Esta spec substitui esse critério por um **bloqueio obrigatório**: número de execuções deve ser ímpar e ≥ 5, sem exceção — não é mais apenas um alerta.

**Escopo desta implementação**: esta spec descreve o comportamento completo e desejado da feature (incluindo a camada de formulário/frontend, User Story 3), para servir de referência a quem for implementar cada parte. A implementação feita nesta branch cobre **apenas o backend** (model/serializer/API). Os itens de frontend (User Story 3, e a parte de FR-006 que fala do formulário) ficam registrados aqui como comportamento esperado, mas **não fazem parte desta entrega** — ficam para uma implementação futura pelo time de frontend.

## Clarifications

### Session 2026-08-19

- Q: Quando alguém carrega um arquivo de configuração salvo anteriormente (US-09, `ConfigurationImporter`) — um fluxo que cria o benchmark direto no banco, sem passar pelo serializer da API de criação/edição — esse número de execuções do arquivo importado também deve ser bloqueado se for par ou menor que 5? → A: Não. Importar um arquivo salvo (US-09) é tratado como restauração de dado existente, não como criação nova — não é bloqueado por esta regra, mesmo criando um registro novo no banco.
- Q: O formulário de criação de benchmark (frontend) deve impedir o envio no próprio campo quando o valor digitado for par ou menor que 5, ou só mostrar uma dica/aviso visual? → A: Deve bloquear o envio localmente (validação client-side), além do texto de apoio; o backend continua validando também como fonte da verdade. (Comportamento desejado documentado para o time de frontend — não implementado nesta branch, ver "Escopo desta implementação" acima.)
- Escopo confirmado pelo usuário: esta branch/PR é responsabilidade do time de backend; nenhuma mudança de frontend deve ser feita aqui, independentemente do que a spec descreva como comportamento ideal.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bloquear criação de benchmark com número de execuções inválido (Priority: P1)

Como responsável por configurar um benchmark, ao criar uma nova configuração de benchmark eu informo quantas vezes cada modelo deve ser executado. O sistema deve me impedir de salvar essa configuração se eu informar um número par ou menor que 5, explicando o motivo (garantir significância estatística e evitar empates na comparação entre modelos).

**Why this priority**: É o comportamento central da feature — sem ele, a regra de negócio simplesmente não existe e configurações inválidas continuam sendo criadas normalmente.

**Independent Test**: Pode ser testado isoladamente enviando uma requisição de criação de benchmark com `number_of_executions` par (ex.: 4) ou menor que 5 (ex.: 3) e verificando que a API recusa a criação com uma mensagem de erro clara.

**Acceptance Scenarios**:

1. **Given** um usuário preenchendo o formulário de novo benchmark, **When** ele informa um número de execuções par (ex.: 10), **Then** o sistema rejeita o envio e exibe uma mensagem explicando que o valor deve ser ímpar.
2. **Given** um usuário preenchendo o formulário de novo benchmark, **When** ele informa um número de execuções ímpar porém menor que 5 (ex.: 3), **Then** o sistema rejeita o envio e exibe uma mensagem explicando que o mínimo é 5.
3. **Given** um usuário preenchendo o formulário de novo benchmark, **When** ele informa um número de execuções ímpar e maior ou igual a 5 (ex.: 5, 7, 9, 21), **Then** o sistema aceita e cria a configuração normalmente.

---

### User Story 2 - Bloquear edição de benchmark existente com valor inválido (Priority: P2)

Como responsável por ajustar uma configuração de benchmark já criada, ao alterar o número de execuções de um benchmark existente, o sistema deve aplicar a mesma regra (ímpar e ≥ 5) usada na criação, sem impedir a edição de outros campos da mesma configuração quando o número de execuções não for alterado.

**Why this priority**: Evita que a validação seja contornada editando um benchmark já salvo; é o complemento natural da User Story 1, mas depende dela existir primeiro.

**Independent Test**: Pode ser testado isoladamente enviando uma requisição de atualização (`PATCH`/`PUT`) alterando `number_of_executions` para um valor inválido em um benchmark já existente e verificando que a API recusa a alteração.

**Acceptance Scenarios**:

1. **Given** um benchmark já existente, **When** o usuário tenta alterar o número de execuções para um valor par, **Then** o sistema rejeita a atualização com a mesma mensagem de erro usada na criação.
2. **Given** um benchmark já existente criado antes desta regra existir (com valor par ou menor que 5), **When** o usuário atualiza qualquer outro campo sem alterar `number_of_executions`, **Then** o sistema permite a atualização normalmente, sem exigir correção do valor antigo.

---

### User Story 3 - Orientar o usuário no formulário antes do envio (Priority: P3) — ⚠️ Fora do escopo desta implementação (frontend)

> Esta user story descreve o comportamento de frontend desejado para a feature, mantida aqui como referência para o time de frontend. **Não é implementada nesta branch** (implementação atual é backend-only — ver "Escopo desta implementação").

Como usuário preenchendo o formulário de novo benchmark, eu quero ver no próprio campo (valor sugerido e/ou texto de apoio) que o número de execuções deve ser ímpar e no mínimo 5, e ter o envio bloqueado localmente se eu digitar um valor inválido, para não descobrir isso só depois de tentar salvar.

**Why this priority**: Melhora a experiência e reduz tentativas frustradas, mas o sistema já fica correto e seguro sem isso — a validação de back-end (User Stories 1 e 2) é o que garante a integridade dos dados.

**Independent Test**: Pode ser testado isoladamente abrindo o formulário de novo benchmark, verificando que o valor padrão sugerido já é ímpar e ≥ 5, que existe um texto de apoio explicando a regra, e que o botão de salvar fica bloqueado (ou o envio é impedido) quando o valor digitado é par ou menor que 5.

**Acceptance Scenarios**:

1. **Given** o formulário de novo benchmark recém-aberto, **When** o usuário observa o campo de número de execuções, **Then** o valor padrão pré-preenchido já é ímpar e maior ou igual a 5.
2. **Given** o formulário de novo benchmark, **When** o usuário foca ou passa o mouse sobre o campo de número de execuções, **Then** um texto de apoio explica que o valor deve ser ímpar e no mínimo 5.
3. **Given** o formulário de novo benchmark, **When** o usuário digita um valor par ou menor que 5 e tenta enviar, **Then** o envio é bloqueado localmente (sem chamar a API) e a mensagem de erro é exibida no próprio campo.

### Edge Cases

- O que acontece se o usuário informar um valor não numérico ou vazio? → Deve continuar caindo na validação de campo obrigatório/numérico já existente, sem relação com esta regra.
- O que acontece se o usuário informar exatamente 5 (mínimo permitido)? → Deve ser aceito, por ser o menor valor ímpar dentro do limite recomendado.
- O que acontece com benchmarks já existentes que têm número de execuções par ou menor que 5 (criados antes desta regra)? → Continuam existindo e sendo executados normalmente; a regra vale apenas para novas gravações do valor (criação ou alteração explícita do campo).
- O que acontece se o usuário informar um número negativo ou zero? → Já é ímpar/par irrelevante nesse caso; a mensagem deve deixar claro que o mínimo é 5, cobrindo também esse caso.
- O que acontece ao importar um arquivo de configuração salvo anteriormente (US-09) com número de execuções par ou menor que 5? → Não é bloqueado por esta regra; é tratado como restauração de dado existente, mesmo que crie um registro novo no banco (ver Clarifications).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST rejeitar a criação de uma configuração de benchmark cujo número de execuções não seja um número ímpar.
- **FR-002**: O sistema MUST rejeitar a criação de uma configuração de benchmark cujo número de execuções seja menor que 5.
- **FR-003**: O sistema MUST aplicar a mesma validação (ímpar e ≥ 5) ao atualizar o número de execuções de uma configuração de benchmark já existente.
- **FR-004**: O sistema MUST permitir atualizar outros campos de uma configuração de benchmark existente sem exigir correção de um número de execuções antigo e inválido, desde que esse campo não esteja sendo alterado na mesma operação.
- **FR-005**: O sistema MUST retornar uma mensagem de erro clara, explicando que o número de execuções precisa ser ímpar e no mínimo 5, quando a validação falhar.
- **FR-006** *(fora de escopo desta implementação — frontend)*: O formulário de criação de benchmark MUST sugerir, por padrão, um número de execuções que já atenda à regra (ímpar e ≥ 5), e MUST bloquear o envio localmente quando o valor digitado for inválido.
- **FR-007**: Esta regra aplica-se apenas à API de criação/edição de benchmark (o ponto de entrada usado por pessoas e integrações externas para gravar um novo valor); não se aplica a registros já persistidos antes da regra existir, nem a fluxos internos que não envolvem entrada de um novo valor para este campo.
- **FR-008**: A importação de uma configuração de benchmark previamente salva (US-09, `ConfigurationImporter`) MUST NOT ser bloqueada por esta regra, mesmo quando o número de execuções do arquivo importado for par ou menor que 5 — esse fluxo é tratado como restauração de dado existente, não como entrada nova sujeita à validação.
- **FR-009**: O valor sugerido por padrão pelo sistema quando nenhum número de execuções é informado MUST já ser ímpar e maior ou igual a 5, consistente com a própria regra que o sistema passa a impor.

### Key Entities

- **Configuração de Benchmark**: representa os parâmetros de uma campanha de testes (nome, modelos avaliados, perfis de hardware, número de execuções, etc.). O atributo relevante para esta feature é o número de execuções — quantas vezes cada modelo é executado dentro dessa configuração, usado posteriormente para calcular médias, variância (boxplot) e desempate em comparações entre modelos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das tentativas de criar ou editar uma configuração de benchmark com número de execuções par ou menor que 5 são recusadas pelo sistema, com mensagem explicativa.
- **SC-002**: 100% das configurações de benchmark criadas após a entrada em vigor desta regra possuem número de execuções ímpar e maior ou igual a 5.
- **SC-003**: O usuário entende o motivo da rejeição sem precisar de suporte — a mensagem de erro sozinha explica a regra (ímpar, mínimo 5).
- **SC-004**: Configurações de benchmark criadas antes desta regra continuam sendo executadas, comparadas e exportadas normalmente, sem exigir migração de dados.

## Assumptions

- A regra vale apenas para o momento em que o valor é informado/alterado (criação do benchmark, ou edição explícita do campo número de execuções) — não é uma restrição permanente sobre o dado já salvo no banco.
- Configurações de benchmark criadas antes desta regra, com valores pares ou menores que 5, não precisam ser corrigidas retroativamente; permanecem válidas para execução, comparação e exportação.
- O valor padrão sugerido no formulário de criação (hoje um valor par, fora da regra) deve ser atualizado para um valor ímpar ≥ 5 — mudança de frontend, fora do escopo desta implementação (ver "Escopo desta implementação").
- Não há um teto máximo definido para o número de execuções nesta feature — apenas o piso de 5 e a exigência de ser ímpar.
- O valor concreto do novo default (ex.: 21, mantendo-o próximo do atual 20) fica a critério da implementação — o requisito formal é o FR-009 acima; a escolha exata é documentada em `plan.md`/`research.md`.
