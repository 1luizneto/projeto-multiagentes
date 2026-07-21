# Phase 0 Research: Exclusão de Perfil de Hardware

Nenhum `NEEDS CLARIFICATION` restou no Technical Context — a US reutiliza integralmente a stack e os padrões já estabelecidos nas US-01/US-02/US-04 (mesmo app, mesma view base, mesmo estilo de logging). As únicas decisões de design foram resolvidas na sessão `/speckit-clarify` (ver spec.md) e são documentadas aqui para registro.

## Decisão 1: Mecanismo de confirmação

- **Decision**: A exclusão exige o query param `confirm=true` na requisição `DELETE`. Ausência ou qualquer valor diferente de `"true"` resulta em `400 Bad Request` sem tocar no perfil.
- **Rationale**: Resolvido em `/speckit-clarify` (sessão 2026-07-08). É a interpretação mais simples do critério de backlog "confirmação explícita antes da exclusão" num contexto de API REST sem frontend — evita um fluxo de dois passos (token de confirmação) sem necessidade comprovada, alinhado ao princípio VI da constituição (Simplicidade e Entrega Incremental).
- **Alternatives considered**:
  - Fluxo em dois passos (preview + token) — rejeitado por complexidade desnecessária nesta fase, sem frontend para orquestrar o fluxo.
  - Sem confirmação no backend (delegada 100% à futura UI) — rejeitado por violar diretamente o critério de aceitação do backlog, que exige a confirmação como parte do comportamento do sistema, não apenas da interface.

## Decisão 2: Endpoint e verbo HTTP

- **Decision**: Reutilizar a rota de detalhe já existente (`/api/v1/hardware-profiles/<pk>/`), adicionando suporte ao verbo `DELETE` na mesma view (`HardwareProfileRetrieveUpdateView` → `HardwareProfileDetailView`, herdando de `generics.RetrieveUpdateDestroyAPIView`).
- **Rationale**: Segue o padrão REST já adotado pelo projeto (US-02 fez o mesmo ao adicionar PUT/PATCH à rota de detalhe). Evita duplicar roteamento e lookup de objeto (404).
- **Alternatives considered**: Endpoint dedicado (ex.: `POST /hardware-profiles/<pk>/delete/`) — rejeitado por fugir da semântica REST padrão sem necessidade; o DELETE HTTP já expressa a intenção corretamente, e o `confirm=true` cobre a exigência de confirmação sem precisar de um verbo/rota diferente.

## Decisão 3: Estratégia de exclusão da FK `ExecutionLog.profile`

- **Decision**: Mudar `execucao_benchmark.ExecutionLog.profile` de `on_delete=models.CASCADE` para `on_delete=models.SET_NULL` (campo passa a ser `null=True`). Nova migration no app `execucao_benchmark`.
- **Rationale**: Verificação direta de `Backend/execucao_benchmark/models.py` mostrou que `ExecutionLog.profile` é uma FK real para `hardware_profiles.HardwareProfile` com `on_delete=CASCADE` — **não** um model duplicado e desacoplado como uma memória de sessão anterior (desatualizada) sugeria. A duplicação existiu no passado mas foi removida no commit `6e0946b "fix: Tirando um models duplicado de execucao_benchmark"`, consolidando a FK real. Sob `CASCADE`, excluir um `HardwareProfile` apaga em cascata todos os `ExecutionLog` que o referenciam — violação direta do critério de aceitação do backlog ("excluir um perfil NÃO deve apagar resultados de benchmarks anteriores") e do FR-006 do spec. `SET_NULL` resolve isso preservando a linha do `ExecutionLog` (todas as métricas, container, duração, logs) e apenas anulando o vínculo direto ao perfil excluído — decisão validada com o usuário (owner do produto) por envolver mudança de schema em outro app.
- **Alternatives considered**:
  - `PROTECT` — bloquearia a exclusão de qualquer perfil já usado em benchmark, tornando-o efetivamente permanente na prática. Rejeitado por contrariar o objetivo central da US-03 (permitir limpar a lista de perfis) — perfis já usados são justamente os candidatos mais prováveis a limpeza depois que o benchmark termina.
  - Snapshot completo (novos campos `profile_name`/`vcpus`/`ram_mb` em `ExecutionLog`, preenchidos na criação do log) — mais completo para reprodutibilidade científica (RNF-02), mas expande o escopo desta US para o fluxo de escrita de execução (`execucao_benchmark/services.py`), pertencente a outra US (US-11/US-17). Rejeitado por esta US especificamente; fica registrado como melhoria futura.

**Nota de correção**: esta decisão substitui a Decisão 3 original deste documento e as assumptions correspondentes em `spec.md`, que assumiam ausência de FK real. `data-model.md` e `plan.md` foram atualizados na mesma sessão para refletir a migration necessária.
