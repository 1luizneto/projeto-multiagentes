# Research: Avaliação de Qualidade em Lote

## 1. Formato da requisição/resposta em lote

**Decision**: Manter `generationConfig.responseMimeType = "application/json"` (igual ao `judge()` de item único hoje) e descrever no próprio texto do prompt que a entrada é um array de itens (`execution_id` + prompt + gabarito + resposta gerada) e que a saída esperada é um array JSON, um objeto `{execution_id, score, rationale}` por item — sem usar `generationConfig.responseSchema` (structured output com schema formal).

**Rationale**: `responseMimeType` já é suficiente pro caso de item único em produção hoje (nenhuma falha de parsing relatada até agora — os problemas reais foram rate limit, não JSON malformado). Adicionar `responseSchema` aumentaria a superfície de configuração (schema JSON a manter em sincronia com o parser) para resolver um risco que ainda não se materializou, contrariando o Princípio VI (YAGNI). Se lotes maiores no futuro mostrarem taxa de erro de formato relevante, `responseSchema` é a evolução natural — decisão adiada até haver evidência.

**Alternatives considered**:
- `responseSchema` com schema formal de array de objetos — mais robusto, mas complexidade adicional não justificada agora.
- Pedir N respostas em texto livre delimitadas por marcador — descartado, mais frágil de parsear que JSON e sem vantagem sobre a abordagem atual.

## 2. Identificação de cada item do lote na resposta

**Decision**: Cada item enviado carrega um `execution_id` (UUID como string); a instrução do prompt exige que a resposta ecoe esse mesmo `execution_id` em cada objeto do array de saída. `judge_batch()` valida cada `execution_id` retornado contra o conjunto dos IDs efetivamente enviados naquele lote — o que não bate é descartado (FR-009), o que falta permanece simplesmente ausente do dict de retorno.

**Rationale**: UUID como string é um identificador estável, já existente (`Execution.id`), sem necessidade de gerar um índice posicional artificial. Usar o próprio identificador de domínio (em vez de posição no array, ex.: `items[2]`) também é mais resiliente a uma eventual reordenação da resposta pelo modelo — o pareamento não depende de ordem.

**Alternatives considered**:
- Índice posicional (0, 1, 2...) — descartado: assume que a ordem da resposta preserva a ordem da requisição, o que não é garantido por um LLM.

## 3. Tratamento de item ausente/inválido vs. lote inteiro ilegível

**Decision**: `judge_batch()` devolve **apenas** os julgamentos válidos, como `dict[execution_id, {score, rationale, raw_response}]`. Um item é válido quando: (a) seu `execution_id` pertence ao lote enviado, (b) `score` é numérico e está em `[0.0, 1.0]`, (c) `rationale` é uma string. Qualquer item que falhe uma dessas condições simplesmente não entra no dict — não há uma lista separada de "erros por item" exposta pelo cliente. Quando a resposta inteira não é parseável como um array JSON de objetos (JSON malformado, resposta vazia, ou JSON válido em estrutura inesperada — decisão de `/speckit-clarify`), `judge_batch()` levanta exceção, igual ao comportamento de `judge()` hoje.

**Rationale**: Simplifica a interface — o chamador (`QualityJudgeService`) só precisa saber "este `execution_id` está no dict de sucesso ou não", sem precisar interpretar motivos de erro por item (que, na prática, todos resultam na mesma ação: registrar como falha isolada, FR-004). Reduz o número de casos que os testes de integração de `evaluate_benchmark()` precisam cobrir, sem perder rastreabilidade — o `raw_response` do lote continua disponível para debug via log de falha do lote.

**Alternatives considered**:
- `judge_batch()` devolver uma tupla `(sucessos, falhas_detalhadas)` com motivo por item — mais informativo, mas motivo por item não é consumido em lugar nenhum hoje (FR-004 só pede isolamento, não uma mensagem específica por causa) — complexidade sem uso real (YAGNI).

## 4. Tamanho do lote como configuração

**Decision**: Novo setting `GEMINI_JUDGE_BATCH_SIZE`, lido de variável de ambiente com `os.environ.get('GEMINI_JUDGE_BATCH_SIZE', '10')` e convertido para `int`, seguindo o mesmo padrão já usado por `GEMINI_MODEL` em `config/settings.py`.

**Rationale**: FR-008 exige que o tamanho seja configurável, não fixo no código. Reaproveitar o padrão já existente (env var com default razoável) mantém consistência com o resto do arquivo de settings, sem introduzir um mecanismo de configuração novo (ex.: tabela no banco, endpoint de admin) que a spec não pede.

**Alternatives considered**:
- Parâmetro explícito na chamada da API de avaliação (`POST /avaliar/?batch_size=N`) — descartado nas Assumptions da spec: tamanho de lote é decisão operacional do backend, não do usuário da API por requisição.

## 5. Falha do lote inteiro: isolamento e logging

**Decision**: `QualityJudgeService.evaluate_benchmark()` envolve a chamada a `judge_batch()` por lote num único `try/except`. Em caso de exceção, todas as execuções daquele lote (não só as que "sobraram" sem julgamento) entram na lista `failures`, com uma mensagem única de erro, e o processamento segue para o próximo lote — mesma estrutura de log estruturado (`logger.warning` com `execution_id`/`error`) já usada hoje por execução, adaptada para logar uma vez por lote com a lista de `execution_ids` afetados no payload (Princípio III).

**Rationale**: Preserva FR-005/SC-003 (falha de lote não propaga pros demais lotes) reaproveitando o mesmo padrão de isolamento por `try/except` já usado no loop atual — só muda a unidade de granularidade (lote em vez de execução individual), sem introduzir um mecanismo de tratamento de erro novo.

**Alternatives considered**: Nenhuma — extensão direta do padrão já existente em `evaluate_benchmark()`.
