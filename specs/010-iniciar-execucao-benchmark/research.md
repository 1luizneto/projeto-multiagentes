# Phase 0 Research: Iniciar Execução de Benchmark

As ambiguidades de produto (escopo, execução sequencial, limite de perfis, retry de OOM) já foram resolvidas na sessão `/speckit-clarify` (ver `spec.md` → Clarifications). Este documento resolve as decisões técnicas deixadas em aberto pela spec — em especial "a forma exata de conectar o mecanismo de restrição via container às chamadas da API Ollama... é uma decisão técnica de implementação, resolvida na fase de planejamento" (spec.md → Assumptions).

## Decisão 1: Granularidade e ciclo de vida do container Ollama restrito

- **Decision**: Um container Ollama de longa duração **por perfil de hardware**, iniciado antes de processar a primeira célula daquele perfil e encerrado depois da última célula daquele perfil (ou ao cancelar/terminar a execução). Todas as células daquele perfil — todos os modelos × prompts × N — são servidas por chamadas HTTP sucessivas contra esse mesmo container, através do `OllamaService` já existente apontado para a porta publicada do container.
- **Rationale**: O critério de aceitação oficial da US-11 ("o container é derrubado e limpo ao fim de cada célula") é satisfeito no nível de perfil sem sacrificar a fidelidade do isolamento: o limite de CPU/RAM do cgroup vale para o container inteiro, então servir várias células sequenciais dentro do mesmo container não relaxa a restrição de recursos — cada inferência individual ainda roda sob o teto de CPU/RAM do perfil, uma de cada vez (execução sequencial, `/speckit-clarify`). Encerrar e recriar o container a cada única inferência forçaria recarregar o modelo do zero (cold start) em toda repetição, o que é desnecessariamente lento e não é exigido por nenhum critério de aceitação desta US especificamente (a distinção cold start/warm inference é escopo da US-13b, fora desta US).
- **Alternatives considered**:
  - Container por célula individual (uma inferência = um container novo): mais fiel a uma leitura literal de "por célula", mas inviabiliza reaproveitar o modelo já carregado em memória entre repetições da mesma célula — custo de cold start pago N vezes em vez de 1. Rejeitado por complexidade/lentidão sem ganho de isolamento correspondente.
  - Um único container Ollama restrito compartilhado para o benchmark inteiro, trocando os limites de CPU/RAM via `docker update` entre perfis: tecnicamente possível (backlog cita `docker update` como alternativa às flags `--cpus`/`--memory`), mas mistura estado entre perfis diferentes (modelo carregado sob um perfil pode continuar residente en memória ao trocar o limite, mascarando o verdadeiro custo de carregar aquele modelo sob o novo perfil). Rejeitado por risco à validade científica dos resultados (RNF-02, reprodutibilidade).

## Decisão 2: Acesso de rede ao container (publicação de porta vs. IP direto)

- **Decision**: Publicar a porta do Ollama (`11434/tcp`) do container para uma porta efêmera do host (`ports={'11434/tcp': None}` no SDK Docker) e apontar o `OllamaService` para `http://localhost:<porta_publicada>`.
- **Rationale**: RNF-03 exige que o framework funcione em Linux e Windows com Docker. No Docker Desktop (Windows/Mac), containers rodam dentro de uma VM e o IP interno do container **não** é diretamente roteável a partir do host — só portas publicadas (`-p`) são alcançáveis. Publicar a porta funciona de forma idêntica nas duas plataformas.
- **Alternatives considered**: Acessar o container pelo IP interno da rede bridge do Docker (`container.attrs["NetworkSettings"]["IPAddress"]`) — funciona em Linux nativo, mas não é confiável no Docker Desktop (Windows), violando RNF-03. Rejeitado.

## Decisão 3: Modelos dentro do container (montagem vs. novo download)

- **Decision**: Montar o diretório de modelos do host (`~/.ollama`, mesmo local usado pelo Ollama nativo/US-05) como volume somente leitura dentro do container Ollama restrito, para que os modelos já baixados fiquem disponíveis sem novo `ollama pull`.
- **Rationale**: Evita dependência de rede durante a execução do benchmark (alinhado ao Princípio I, Localidade Total dos Dados) e evita o custo de re-baixar modelos potencialmente grandes (GBs) toda vez que um container de perfil é criado.
- **Alternatives considered**: Fazer `ollama pull` de dentro do container a cada execução — rejeitado por dependência de rede evitável e tempo de execução inflado sem necessidade, já que o modelo já foi baixado e validado na US-05.

## Decisão 4: Falha do processo Ollama por OOM em uma célula específica

- **Decision**: Se o container/processo Ollama de um perfil morrer por OOM no meio do processamento de uma célula (detectável via `container.attrs["State"]["OOMKilled"]`, mesmo mecanismo já usado por `ExecutorDeContainer.verificou_oom`), a célula em andamento é marcada como falha (sem retry, conforme `/speckit-clarify`) e o container daquele perfil é reiniciado automaticamente antes de processar a próxima célula pendente do mesmo perfil.
- **Rationale**: Um OOM mata o processo Ollama dentro do container — sem reiniciar o container, todas as células subsequentes daquele perfil falhariam por erro de conexão, não por OOM de fato, mascarando a causa raiz nos logs/resultados. Reiniciar automaticamente permite que o benchmark continue coletando dados para as demais células (algumas podem não estourar o limite, ex.: prompts mais curtos), consistente com FR-005 ("continuar processando as demais células").
- **Alternatives considered**: Abortar todo o restante das células daquele perfil após o primeiro OOM — mais simples, mas descarta dados potencialmente válidos (nem toda célula do mesmo perfil necessariamente estoura RAM) e contraria FR-005/SC-004, que exigem que uma falha pontual não impeça a conclusão das demais células.

## Decisão 5: Extensão de `ExecutorDeContainer` (US-11) sem alterar os métodos existentes

- **Decision**: Adicionar um novo método, `iniciar_servico_restrito(imagem, perfil, portas, volumes=None, comando=None)`, para o caso de uso "container de longa duração, não espera saída". Os métodos existentes (`rodar_container`, `esperar_e_coletar`, `executar_tarefa`) permanecem inalterados.
- **Rationale**: `rodar_container`/`esperar_e_coletar` implementam um padrão job one-shot (cria, espera sair via `container.wait()`, coleta resultado, remove) — adequado para uma tarefa que roda e termina. Um servidor Ollama restrito tem ciclo de vida oposto (fica de pé recebendo requisições até ser explicitamente encerrado). Forçar os dois padrões dentro do mesmo método aumentaria a complexidade condicional de um método já usado e testado por outra US. Ver também Complexity Tracking em `plan.md`.
- **Alternatives considered**: Generalizar `rodar_container` com um parâmetro `aguardar_saida: bool` — rejeitado por acoplar dois ciclos de vida bem diferentes (job vs. serviço) numa única função, contrariando o Princípio VI (simplicidade); um método novo e pequeno é mais simples de entender, testar e não arrisca quebrar o comportamento já validado da US-11.

## Decisão 6: Limite de perfis por benchmark como parâmetro configurável

- **Decision**: `MAX_HARDWARE_PROFILES_PER_BENCHMARK = 5` como setting Django em `config/settings.py`, referenciado por `ConfigurationValidator.validate_hardware_profiles`.
- **Rationale**: Decisão explícita do usuário em `/speckit-clarify` — "coloca isso como um parâmetro, que seja fácil de mudar". Um setting é o ponto de configuração mais simples e idiomático em Django para um valor que deve poder mudar sem alterar lógica de código.
- **Alternatives considered**: Hardcode direto no validador (padrão já usado pelo limite de 3 modelos em `validate_3_models_limit`) — rejeitado nesta US especificamente porque o usuário pediu explicitamente configurabilidade; a inconsistência resultante com o limite de modelos (hardcoded) fica registrada aqui para uma futura padronização, fora do escopo desta US.

## Decisão 7: Como a execução sequencial forçada é implementada

- **Decision**: Em `BenchmarkExecutor.execute_all`, quando `benchmark.hardware_profiles.exists()` for verdadeiro, o parâmetro `strategy` recebido é ignorado e a execução roda com `max_workers=1` (equivalente à estratégia `SEQUENTIAL` já existente), independentemente do valor solicitado pelo chamador.
- **Rationale**: Decisão de produto já tomada em `/speckit-clarify` — esta decisão técnica apenas escolhe o ponto de aplicação (early override dentro de `execute_all`, antes de resolver `workers_map`) para minimizar a mudança de código, reaproveitando a lógica sequencial (`max_workers == 1`) já existente e testada.
- **Alternatives considered**: Rejeitar a requisição de execução com erro se `strategy != SEQUENTIAL` e houver perfis associados — mais explícito para o chamador, mas adiciona um novo caso de erro não pedido pela spec (FR-011 exige apenas que o sistema *ignore* a estratégia paralela, não que rejeite a requisição). Rejeitado por escopo.
