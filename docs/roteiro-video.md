# Roteiro do vídeo final (até 10 min)

Gravação de tela com narração. Os tempos são um guia, somando cerca de 9 min
para deixar folga. Os números entre **[ ]** saem da rodada completa
(`reports/classif-final/run-1/` e `simulacao_resumo.csv`).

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
5. Mostrar o `resumo.csv` impresso no terminal.

**Fala:** a entrada é a avaliação e a saída é o rótulo normalizado. A
normalização é determinística, sem LLM juiz. Falhas e respostas inválidas
contam como erro.

## 4:00–6:30 — Resultados da avaliação completa

**Na tela:** a tabela da seção 3.1 do relatório ou um gráfico.

- O que foi testado: 300 itens × 3 modelos, todos em Q4_K_M, configuração
  fixa.
- O que esperávamos: o modelo maior (gemma2 2B) mais preciso e mais lento.
- O que observamos: **[acurácia, F1, latência warm, RAM de cada modelo]**.
- Matriz de confusão: onde os modelos erram. A expectativa é a classe
  neutra. **[confirmar]**

## 6:30–8:30 — Comparação decisiva: o agente contra o script e as regras

**Na tela:** `simulacao_resumo.csv` e um trecho do `agente_log.jsonl`, com o
prompt e a justificativa de uma decisão.

- Baseline: o script exaustivo, que testa os 900.
- Regras simples: halving e racing.
- Agente: Gemini, com controles e fallback.
- Comparar escolha correta, economia de testes e custo do agente:
  **[números]**.
- Mostrar uma decisão do agente com a justificativa dele.

## 8:30–9:30 — Conclusão e limitação

- O que os testes revelaram: **[modelo recomendado e se o agente compensa o
  custo em relação ao racing]**.
- Uma limitação relevante: hardware simulado num Mac, só em CPU e sem
  temperatura, ou o agente avaliado só em replay. Escolher a que mais pesou
  nos resultados.
- O que melhoraríamos primeiro: **[da seção 5 do relatório]**.

## Antes de subir

- Subir no Google Drive, dar ao professor permissão de **visualização** e
  testar o link numa janela anônima.
- Colocar o link no fim do relatório.
