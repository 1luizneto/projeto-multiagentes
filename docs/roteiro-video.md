# Roteiro do vídeo final (até 10 min)

Gravação de tela com narração. Os tempos são um guia, somando cerca de 9 min
para deixar folga. Os números saem da rodada completa
(`reports/classif-final/run-1/` e `reports/classif-final/planejamento/`).

## Slides

Base visual da gravação: [`docs/slides/slides.pdf`](slides/slides.pdf) (13
slides; a fonte editável é `slides.html`).

| Tempo | Slides | Parte |
|---|---|---|
| 0:00–1:00 | 1–2 | Contexto e problema |
| 1:00–2:30 | 3–5 | O que mudou com o feedback da Sprint 0, arquitetura, achado da quantização |
| 2:30–4:00 | 6 + frontend | Caso representativo (b2w-0011): em "Resultados" → "Ver respostas" |
| 4:00–6:00 | 7–8 + frontend | Resultados e classe neutra; matriz comparativa no frontend |
| 6:00–8:30 | 9–11 | Estratégias, comparação decisiva, uma decisão do agente |
| 8:30–9:30 | 12–13 | Conclusão, limitação e evolução |

**Fala do slide 3 (o que mudou):** o projeto começou como uma plataforma
genérica de benchmark, com prompts livres e nota do Gemini. O professor pediu
uma tarefa com medida de qualidade, três modelos num perfil, configuração
fixa, warm e cold separados, falhas registradas e um planejador comparado ao
script e a regras simples. Cada linha da tabela é um desses pedidos e o que
foi feito. O achado mais importante veio de fixar a configuração: as tags
padrão misturavam quantizações (slide 5).

## 0:00–1:30 — Contexto

**Na tela:** o README ou o diagrama de arquitetura (`docs/arquitetura.md`).

**Fala:**
- Problema: escolher um modelo de linguagem pequeno para um dispositivo de
  borda. Velocidade e memória não bastam, é preciso medir a qualidade nas
  mesmas restrições de hardware.
- O que a aplicação faz: roda cada modelo num container Docker limitado a
  2 vCPUs e 4 GB, mede a qualidade numa tarefa com gabarito (sentimento de
  avaliações da B2W) e o custo (latência e RAM).
- A parte multiagente: um agente planejador (Gemini) decide quais testes
  fazer e descarta cedo os modelos que não vão ganhar.

## 1:30–4:00 — Demonstração: um caso representativo

**Na tela:** o terminal.

1. Mostrar uma linha da amostra (`b2w_sentimento_300.csv`): o texto da
   avaliação e o rótulo esperado.
2. Mostrar o prompt fixo (`PROMPT_TEMPLATE` em `dataset.py`).
3. Rodar (ou mostrar já rodado) o teste rápido:
   `setup_classification_benchmark --limit 30` e
   `run_classification_benchmark`.
4. Abrir `execucoes.csv` e seguir **o mesmo item** nos três modelos: a
   resposta bruta, o rótulo previsto, se acertou e a latência. Escolher um
   item em que um modelo acerta e outro erra, de preferência um neutro.
   Sugestão: **b2w-0011**, "o celular até o momento tem atendido as minhas
   necessidades" (nota 3, neutro). O gemma2 responde neutro (19,7 s), o
   qwen2.5 responde positivo (9,7 s) e o llama3.2 responde negativo (4,0 s).
   Num só item aparecem a dificuldade do neutro e a troca entre qualidade e
   latência.
5. Mostrar o `resumo.csv` impresso no terminal.

**Fala:** a entrada é a avaliação e a saída é o rótulo normalizado. A
normalização é determinística, sem LLM juiz. Falhas e respostas inválidas
contam como erro.

## 4:00–6:30 — Resultados da avaliação completa

**Na tela:** a tabela da seção 3.1 do relatório ou um gráfico.

- O que foi testado: 300 itens × 3 modelos, todos em Q4_K_M, configuração
  fixa.
- O que esperávamos: o modelo maior (gemma2 2B) mais preciso e mais lento.
- O que observamos (899 de 900 concluídas, sem respostas inválidas):
  - gemma2: acurácia 0,679, F1 0,623, 16,1 s warm, **4096 MB, no teto do
    perfil, com 1 OOM**;
  - qwen2.5: 0,650, 0,559, 8,0 s, 1767 MB;
  - llama3.2: 0,370, 0,237, 5,4 s, 1739 MB. Responde "negativo" em 285 das
    300.
- Gemma2 e qwen2.5 estão a 2,9 pontos, com intervalos de confiança
  sobrepostos. O qwen2.5 tem metade da latência e menos da metade da RAM.
- Matriz de confusão: confirmado, o erro principal é a classe neutra. O
  gemma2 acerta 19 de 100 neutros, o qwen2.5 só 8 e o llama3.2 nenhum.

## 6:30–8:30 — Comparação decisiva: o agente contra o script e as regras

**Na tela:** `simulacao_resumo.csv` e um trecho do `agente_log.jsonl`, com o
prompt e a justificativa de uma decisão.

- Baseline: o script exaustivo, que testa os 900.
- Regras simples: halving e racing.
- Agente: Gemini, com controles e fallback.
- Comparar escolha correta, economia de testes e custo do agente:
  - exaustivo: 900 testes, 8631 s;
  - halving: 140 testes (−84%), mas escolhe o modelo errado em 27% das
    ordens;
  - racing: 653 testes (−27%, −15% de tempo) e **sempre** escolhe o mesmo
    modelo do exaustivo;
  - agente (`gemini-3.6-flash`, 5 sementes): 632 testes (−30%) e sempre
    escolhe certo. Custo: 6 chamadas, ~8,5 mil tokens e ~56 s por execução, e
    4 das 30 chamadas caíram no fallback por erro 503;
  - mostrar uma decisão do `agente_log.jsonl`. A primeira descarta o llama3.2
    e mantém gemma2 e qwen2.5, porque "os intervalos de confiança ainda se
    sobrepõem".
- Por que o racing economizou pouco: os dois melhores modelos estão
  próximos demais para separar com 95% de confiança.

## 8:30–9:30 — Conclusão e limitação

- O que os testes revelaram: pela acurácia vence o gemma2, mas ele estoura
  a memória do perfil. Para o dispositivo, o qwen2.5 é a escolha prática
  (−2,9 pontos, 2× mais rápido e sem OOM). Entre os planejadores, o racing é
  quem economiza sem trocar o vencedor, junto com o agente. O agente economiza
  um pouco mais, mas, descontado o tempo das chamadas, ganha só ~1% e depende
  de um serviço que falhou em 13% das vezes. Neste cenário, a regra simples
  basta.
- Uma limitação relevante: hardware simulado num Mac, só em CPU e sem
  temperatura, ou o agente avaliado só em replay. Escolher a que mais pesou
  nos resultados.
- O que melhoraríamos primeiro: um critério multiobjetivo (acurácia,
  latência e RAM) e uma parada por equivalência prática no racing.

## Antes de subir

- Subir no Google Drive, dar ao professor permissão de **visualização** e
  testar o link numa janela anônima.
- Colocar o link no fim do relatório.
