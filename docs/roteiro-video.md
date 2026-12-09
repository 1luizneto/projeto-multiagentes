# Roteiro do vídeo final (até 10 min)

O vídeo é gravado em **duas partes** e juntado depois. Os números saem da
rodada completa (`reports/classif-final/run-1/` e
`reports/classif-final/planejamento/`).

| Parte | Quem grava | Duração | Conteúdo |
|---|---|---|---|
| 1 | Luiz | 2 min | Demonstração na plataforma |
| 2 | Gabriel | 8 min | Slides 1–13 ([`docs/slides/slides.pdf`](slides/slides.pdf)) |

## Montagem

O professor pede que o vídeo **termine** com a conclusão, uma limitação e a
comparação decisiva. Ordem recomendada:

1. Slides 1–11 (parte 2, até 6:20);
2. Demonstração (parte 1, 2 min);
3. Slides 12–13 (parte 2, de 6:20 ao fim).

Para facilitar o corte, o Gabriel faz uma pausa de 2 s ao passar do slide 11
para o 12. Se preferirem não cortar, a demonstração pode vir antes dos
slides; o vídeo continua terminando na conclusão.

# Parte 1 — Demonstração na plataforma (Luiz, 2 min)

**Na tela:** o navegador em
`http://localhost:3000/resultados/4486eb6a-0a73-46bf-95fe-4ce390aa2aac`
(com o Docker, o backend e o frontend ligados). Antes de gravar: página já
carregada, outras abas fechadas e zoom no navegador (Cmd +) para os números
ficarem legíveis.

| Tempo | Na tela | Fala |
|---|---|---|
| 0:00–0:20 | Topo da página do benchmark | "Esta é a plataforma rodando: benchmark de sentimento, perfil 2 vCPUs e 4 GB, três modelos em Q4_K_M, 900 execuções gravadas." |
| 0:20–1:00 | "Ver respostas" → item **b2w-0011** | "O mesmo item nos três modelos: o gemma2 acerta neutro em 19,7 s, o qwen2.5 diz positivo em 9,7 s e o llama3.2 diz negativo em 4 s. Qualidade contra latência num item só." |
| 1:00–1:45 | Matriz comparativa | "Qualidade é a acurácia, sem juiz: gemma2 0,68, qwen2.5 0,65, llama3.2 0,37. O gemma2 encosta no teto de 4096 MB de RAM, e o qwen2.5 usa menos da metade, com metade da latência." |
| 1:45–2:00 | Fronteira de Pareto | "Cada modelo vence numa dimensão, por isso os três estão na fronteira. Os números dos slides saem daqui, das execuções reais nos containers limitados." |

Não rodar um benchmark novo ao vivo: as 900 inferências levam mais de 2 h.

# Parte 2 — Slides (Gabriel, 8 min)

| Tempo | Slides | Parte |
|---|---|---|
| 0:00–0:50 | 1–2 | Contexto e problema |
| 0:50–2:10 | 3–5 | O que mudou com o feedback da Sprint 0, arquitetura, achado da quantização |
| 2:10–3:00 | 6 | Caso representativo (b2w-0011) |
| 3:00–4:20 | 7–8 | Resultados e classe neutra |
| 4:20–6:20 | 9–11 | Estratégias, comparação decisiva, uma decisão do agente |
| 6:20–8:00 | 12–13 | Conclusão, limitação e evolução |

**Fala do slide 3 (o que mudou):** o projeto começou como uma plataforma
genérica de benchmark, com prompts livres e nota do Gemini. O professor pediu
uma tarefa com medida de qualidade, três modelos num perfil, configuração
fixa, warm e cold separados, falhas registradas e um planejador comparado ao
script e a regras simples. Cada linha da tabela é um desses pedidos e o que
foi feito. O achado mais importante veio de fixar a configuração: as tags
padrão misturavam quantizações (slide 5).

## 0:00–0:50 — Contexto (slides 1–2)

- Problema: escolher um modelo de linguagem pequeno para um dispositivo de
  borda. Velocidade e memória não bastam, é preciso medir a qualidade nas
  mesmas restrições de hardware.
- O que a aplicação faz: roda cada modelo num container Docker limitado a
  2 vCPUs e 4 GB, mede a qualidade numa tarefa com gabarito (sentimento de
  avaliações da B2W) e o custo (latência e RAM).
- A parte multiagente: um agente planejador (Gemini) decide quais testes
  fazer e descarta cedo os modelos que não vão ganhar.

## 0:50–2:10 — O que mudou e arquitetura (slides 3–5)

Usar a fala do slide 3 acima. No slide 4, os dois papéis de agente
(executores e planejador). No slide 5, a quantização misturada e a
configuração fixa.

## 2:10–3:00 — Caso representativo (slide 6)

**b2w-0011**, "o celular até o momento tem atendido as minhas necessidades"
(nota 3, neutro). O gemma2 responde neutro (19,7 s), o qwen2.5 responde
positivo (9,7 s) e o llama3.2 responde negativo (4,0 s). Num só item aparecem
a dificuldade do neutro e a troca entre qualidade e latência.

**Fala:** a entrada é a avaliação e a saída é o rótulo normalizado. A
normalização é determinística, sem LLM juiz. Falhas e respostas inválidas
contam como erro.

## 3:00–4:20 — Resultados da avaliação completa (slides 7–8)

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
- Classe neutra: o erro principal. O gemma2 acerta 19 de 100 neutros, o
  qwen2.5 só 8 e o llama3.2 nenhum.

## 4:20–6:20 — Comparação decisiva: o agente contra o script e as regras (slides 9–11)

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
    4 das 30 chamadas caíram no fallback por erro 503.
- Slide 11: a primeira decisão descarta o llama3.2 e mantém gemma2 e
  qwen2.5, porque "os intervalos de confiança ainda se sobrepõem".
- Por que o racing economizou pouco: os dois melhores modelos estão
  próximos demais para separar com 95% de confiança.

## 6:20–8:00 — Conclusão e limitação (slides 12–13)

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

- Juntar as duas partes na ordem da seção "Montagem" e conferir que o
  total fica em até 10 min.
- Subir no Google Drive, dar ao professor permissão de **visualização** e
  testar o link numa janela anônima.
- Colocar o link no fim do relatório.
