# Design: Dashboard Real Data Integration & 90s Retro-Computing UI Overhaul

- **Data:** 2026-09-08
- **Branch:** `scrum-94-dados-reais-dashboard`
- **Status:** Aprovado para Implementação

---

## 1. Visão Geral & Contexto

O objetivo deste projeto é atender aos requisitos da sprint final do framework **Edge SLM Benchmark**:
1. **Substituição dos dados mockados da Dashboard por métricas reais salvas no banco de dados:** Total de modelos baixados, benchmarks executados, perfis de hardware definidos, volume total de tokens processados e telemetria agregada (Tokens/s, TTFT e RAM de pico), consumindo a API Django documentada no YAML OpenAPI (`Edge SLM Benchmark Framework API(3).yaml`).
2. **Repaginação estética do Frontend com fidelidade aos computadores industriais dos anos 90:** Substituir o componente 3D improvisado (`InteractiveSoc`) por uma estação de trabalho industrial retro dos anos 90 (estilo terminais CRT *Black Mesa* / Sun / SGI), com monitor de fósforo, linhas de varredura (*scanlines*), terminal com telemetria em tempo real, botão "TURBO" mecânico interativo e display digital de 7 segmentos, mantendo o paralaxe e a paleta âmbar/esmeralda da aplicação.

---

## 2. Etapa 1: Arquitetura de Dados & Camada de Serviços

### 2.1 Mapeamento de Endpoints do Backend

A Dashboard consumirá em paralelo (via `Promise.allSettled` com tratamento de falhas) os seguintes endpoints da API:

| Endpoint | Parâmetros / Filtro | Métrica Extraída |
| :--- | :--- | :--- |
| `/api/v1/benchmarks/modelos/` | N/A | `totalDownloadedModels` (`is_downloaded === true`) e `totalModels` |
| `/api/v1/benchmarks/benchmarks/` | N/A | `completedBenchmarks` (status `COMPLETED` ou total de jobs) |
| `/api/v1/hardware-profiles/` | N/A | `totalHardwareProfiles` (perfis edge cadastrados) |
| `/api/v1/benchmarks/execucoes/` | N/A | `totalTokens` (soma de `generated_tokens`), `averageTps` (média de tokens/s), `averageTtft` (média de response_time), `peakRam` (máximo de `ram_peak_gb`) |

### 2.2 Estrutura do Novo Serviço (`src/lib/services/dashboard-service.ts`)

```typescript
export interface DashboardMetrics {
  downloadedModels: number;
  totalModels: number;
  completedBenchmarks: number;
  totalBenchmarks: number;
  hardwareProfilesCount: number;
  totalTokensProcessed: number;
  formattedTokens: string; // Ex: "14.2k" ou "1.5M"
  averageTps: number | null; // Ex: 18.4
  averageTtft: number | null; // Ex: 1.12
  peakRamGb: number | null; // Ex: 3.8
  isLoading: boolean;
  error: string | null;
}
```

### 2.3 Regras de Agregação & Fallbacks
- **Formatação de Tokens:** Formatação com sufixo `k` ou `M` caso exceda 1.000 tokens (ex: `12.5k`).
- **Resiliência a Falhas:** Caso o backend esteja inicializando ou uma das rotas falhe, o serviço utiliza valores padrão numéricos (`0` e `null`) sem derrubar a interface.
- **Header Dinâmico:** O subtítulo superior da Dashboard passará a exibir `X PERFIS ATIVOS` baseado em `hardwareProfilesCount`.

---

## 3. Etapa 2: Estação CRT Industrial dos Anos 90 (`RetroWorkstation`)

### 3.1 Arquitetura do Componente (`src/components/retro-workstation.tsx`)

O novo componente substitui o antigo `InteractiveSoc` e `IsoModel` na Dashboard, trazendo elementos autênticos de computação dos anos 90:

1. **Gabinete & Chassi Industrial:**
   - Textura chanfrada de chassi bege/grafite industrial dos anos 90 com aletas de ventilação estampadas e parafusos de fixação.
   - **Botão TURBO Mecânico:** Botão interativo que alterna entre `NORMAL (33 MHz)` e `TURBO (66 MHz)`. O clique atualiza o LED frontal (âmbar fosforescente) e o display de clock.
   - **Display de 7 Segmentos:** Mostrador digital verde/âmbar que reflete o TPS atual ou o clock da máquina.
2. **Monitor CRT Cilíndrico:**
   - Bezel cinza-industrial com curvatura de tela dos anos 90.
   - Linhas de varredura (*scanlines*) e leve distorção de fósforo.
   - Tela com stream de telemetria ao vivo:
     ```text
     EDGE-SLM WORKSTATION v1.996
     [ROM] BIOS CHECK: OK
     [SLM] {downloadedModels} MODELOS PRONTOS
     [JOB] {completedBenchmarks} EXECUCOES
     [MEM] {peakRamGb}GB ALLOCATED
     C:\EDGE\BENCH> run_telemetry.sys_
     ```
   - Cursor de bloco piscante (`█`).
3. **Tags Flutuantes Integradas:**
   - Exibição de dados reais com design de plaquetas industriais de identificação com rebites:
     - `Tokens/s`: valor real ou `0.0`
     - `TTFT`: valor real em segundos ou `0.00 s`
     - `RAM pico`: valor real em GB ou `0.0 GB`
   - Física de paralaxe suave baseada no cursor do mouse preservada com `useMotionValue` e `useSpring`.

---

## 4. Polimento e Coesão Visual no Restante do Site

1. **Dashboard (`/`):**
   - 4 blocos inferiores atualizados:
     - Bloco 1: `{ valor: downloadedModels, label: "Modelos Baixados", sub: "Prontos para inferência" }`
     - Bloco 2: `{ valor: completedBenchmarks, label: "Benchmarks Executados", sub: "Jobs concluídos" }`
     - Bloco 3: `{ valor: hardwareProfilesCount, label: "Perfis Definidos", sub: "Matrizes edge cadastradas" }`
     - Bloco 4: `{ valor: formattedTokens, label: "Tokens Processados", sub: "Volume inferido acumulado" }`
2. **Telas Secundárias (`/benchmarks`, `/hardware`, `/prompts`, `/resultados`):**
   - Uniformização de títulos com formato de comandos DOS/POSIX (`C:\EDGE\SYS>`).
   - Badges e tabelas compactas mantendo tipografia `JetBrains Mono` e bordas retro-modernas.

---

## 5. Plano de Testes e Validação Local

1. **Execução do Backend Django:**
   - Comando: `Backend\venv\Scripts\python.exe Backend\manage.py runserver 8000`
   - Validação da disponibilidade das rotas `/api/v1/benchmarks/modelos/`, `/api/v1/benchmarks/benchmarks/`, `/api/v1/hardware-profiles/`, `/api/v1/benchmarks/execucoes/`.
2. **Execução do Frontend Next.js:**
   - Comando: `npm run dev` na pasta `Frontend/`
   - Acesso em `http://localhost:3000` e verificação da renderização das métricas reais nos 4 blocos e nas tags flutuantes.
   - Interação com o botão Turbo e o paralaxe do mouse na estação CRT.
3. **Build de Produção:**
   - Comando: `npm run build` garantindo zero erros de TypeScript e compilação limpa do Turbopack.
