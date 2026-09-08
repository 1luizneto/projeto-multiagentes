# Dashboard Real Data Integration & 90s Retro-Computing UI Overhaul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Conectar a Dashboard (`Frontend/src/app/page.tsx`) às rotas reais da API Django (documentadas no YAML OpenAPI) para exibir dados reais de modelos, benchmarks, perfis e tokens, e substituir os efeitos 3D improvisados por uma autêntica estação de trabalho industrial dos anos 90 (`RetroWorkstation`) com monitor CRT, scanlines, botão Turbo e telemetria ao vivo.

**Architecture:** Criar um serviço dedicado `dashboard-service.ts` que consome as rotas `/benchmarks/modelos/`, `/benchmarks/benchmarks/`, `/hardware-profiles/` e `/benchmarks/execucoes/` com agregação resiliente de métricas. Construir o componente `retro-workstation.tsx` modelado em estética industrial dos anos 90 com interação mecânica e paralaxe suave, integrando-o à Dashboard e mantendo a harmonia visual em todo o site.

**Tech Stack:** Next.js 16 (App Router, Turbopack), React 19, TypeScript, Tailwind CSS 4, Framer Motion, Lucide Icons, Django REST Framework backend.

**Spec:** `docs/superpowers/specs/2026-09-08-dashboard-real-data-and-90s-ui-revamp-design.md`

## Global Constraints

- Manter 100% da identidade retro anos 90 / terminal industrial Half-Life (fontes monoespacadas, paleta âmbar/esmeralda, sem bibliotecas 3D pesadas de alta tecnologia futurista).
- Garantir resiliência: se o backend estiver vazio ou com zero execuções, a UI deve exibir zeros e traços elegantes sem disparar erros de runtime.
- Executar e validar com `npm run build` (Turbopack) com zero warnings ou erros de tipagem.

---

### Task 1: Camada de Serviço de Métricas da Dashboard

**Files:**
- Create: `Frontend/src/lib/services/dashboard-service.ts`

**Interfaces:**
- Consumes: `fetchAPI` de `Frontend/src/lib/api.ts`
- Produces: `dashboardService.getMetrics(): Promise<DashboardMetrics>`

- [ ] **Passo 1: Criar a interface `DashboardMetrics` e métodos de cálculo**
  Definir tipagem com `downloadedModels`, `totalModels`, `completedBenchmarks`, `totalBenchmarks`, `hardwareProfilesCount`, `totalTokensProcessed`, `formattedTokens`, `averageTps`, `averageTtft`, `peakRamGb`.
- [ ] **Passo 2: Implementar chamadas paralelas com `Promise.allSettled`**
  Buscar `/benchmarks/modelos/`, `/benchmarks/benchmarks/`, `/hardware-profiles/` e `/benchmarks/execucoes/`.
- [ ] **Passo 3: Implementar agregações de telemetria**
  Filtrar `is_downloaded === true`, somar `generated_tokens`, calcular média de `(generated_tokens / response_time)` para TPS e extrair `ram_peak_gb`.
- [ ] **Passo 4: Validar tipagem e exportação do serviço**

---

### Task 2: Componente Estação CRT Industrial dos Anos 90 (`RetroWorkstation`)

**Files:**
- Create: `Frontend/src/components/retro-workstation.tsx`
- Modify: `Frontend/src/app/globals.css` (estilos utilitários retro para scanlines e CRT glow sutil)

**Interfaces:**
- Consumes: `DashboardMetrics` (para exibir logs de boot reais e valores nas tags)
- Produces: `<RetroWorkstation metrics={metrics} />`

- [ ] **Passo 1: Criar estilos de scanline e tela CRT no `globals.css`**
  Definir classes leves CSS para o monitor CRT (leve curvatura, linhas horizontais tênues, phosphor amber glow).
- [ ] **Passo 2: Implementar o gabinete industrial e o monitor CRT**
  Criar a moldura cinza/bege industrial dos anos 90 com aletas de ventilação, chanfros e relevos mecânicos críveis.
- [ ] **Passo 3: Implementar o botão TURBO mecânico e display digital de 7 segmentos**
  Adicionar estado interativo que alterna entre `33 MHz` (NORMAL) e `66 MHz` (TURBO), com LED indicador âmbar/verde tátil.
- [ ] **Passo 4: Integrar telemetria ao vivo na tela do monitor e tags flutuantes**
  Exibir logs do sistema baseados nas métricas reais carregadas e tags flutuantes de identificação industrial (`Tokens/s`, `TTFT`, `RAM pico`).
- [ ] **Passo 5: Conectar a física de paralaxe suave ao cursor do mouse com Framer Motion**

---

### Task 3: Integração Completa na Tela de Dashboard

**Files:**
- Modify: `Frontend/src/app/page.tsx`

**Interfaces:**
- Consumes: `dashboardService.getMetrics()` e `<RetroWorkstation />`
- Produces: Página de Dashboard atualizada com dados reais e novo visual

- [ ] **Passo 1: Adicionar carregamento de métricas no `useEffect` com estados de loading e erro**
- [ ] **Passo 2: Atualizar o cabeçalho superior para refletir perfis ativos reais**
  Exibir `Sprint · ${metrics.hardwareProfilesCount} perfis ativos`.
- [ ] **Passo 3: Substituir `InteractiveSoc` pelo novo `<RetroWorkstation />`**
- [ ] **Passo 4: Atualizar os 4 blocos inferiores do grid aprovado**
  - Bloco 1: `{ k: "Modelos Baixados", v: downloadedModels, desc: "Prontos para inferência" }`
  - Bloco 2: `{ k: "Benchmarks", v: completedBenchmarks, desc: "Execuções concluídas" }`
  - Bloco 3: `{ k: "Hardware Edge", v: hardwareProfilesCount, desc: "Perfis configurados" }`
  - Bloco 4: `{ k: "Tokens Processados", v: formattedTokens, desc: "Volume total inferido" }`
- [ ] **Passo 5: Testar transições e responsividade da Dashboard**

---

### Task 4: Harmonização Visual Anos 90 nas Demais Telas

**Files:**
- Modify: `Frontend/src/app/benchmarks/page.tsx`
- Modify: `Frontend/src/app/hardware/page.tsx`
- Modify: `Frontend/src/app/prompts/page.tsx`

- [ ] **Passo 1: Verificar e alinhar badges e cabeçalhos em `/benchmarks`**
- [ ] **Passo 2: Verificar e alinhar especificações técnicas em `/hardware`**
- [ ] **Passo 3: Verificar e alinhar visual de diretório de arquivos em `/prompts`**

---

### Task 5: Validação Final, Testes e Build

**Files:**
- N/A

- [ ] **Passo 1: Executar `npm run build` no diretório `Frontend/` e certificar 0 erros**
- [ ] **Passo 2: Validar consumo local com a API Django ativa em `http://127.0.0.1:8000/`**
- [ ] **Passo 3: Elaborar instruções de teste para aprovação do usuário antes do merge**
