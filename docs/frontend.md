# Frontend (Next.js)

Dashboard web para configurar perfis de hardware, montar benchmarks, disparar execuções e
acompanhar progresso/resultados. Construído com Next.js 16 (App Router) e React 19.

---

## 1. Estrutura de pastas

```
Frontend/
├── src/
│   ├── app/                        # App Router (rotas por pasta)
│   │   ├── layout.tsx              # Layout raiz: sidebar + tema + toaster
│   │   ├── page.tsx                # Home (landing — template inicial)
│   │   ├── globals.css
│   │   ├── hardware/
│   │   │   ├── page.tsx            # Lista de perfis de hardware
│   │   │   ├── novo/page.tsx       # Criar perfil
│   │   │   └── [id]/page.tsx       # Detalhe/editar perfil
│   │   └── benchmarks/
│   │       ├── page.tsx            # Lista de benchmarks (grid/lista + progresso)
│   │       ├── novo/page.tsx       # Criar benchmark
│   │       └── [id]/page.tsx       # Detalhe: config, progresso, resultados, executar
│   ├── components/
│   │   ├── app-sidebar.tsx         # Navegação lateral (Hardware / Benchmarks)
│   │   ├── theme-provider.tsx  theme-toggle.tsx
│   │   └── ui/                     # Componentes shadcn/ui (button, card, dialog, table...)
│   ├── hooks/use-mobile.ts
│   └── lib/
│       ├── api.ts                  # Camada de conexão com o backend
│       └── utils.ts                # cn() e helpers
├── next.config.ts                  # reactCompiler: true
├── components.json                 # Config do shadcn/ui
├── tsconfig.json  eslint.config.mjs  postcss.config.mjs
```

---

## 2. Camada de conexão com o backend (`src/lib/api.ts`)

Todo acesso à API passa por uma única função `fetchAPI(endpoint, options)`:

- **Base URL**: `https://pointless-upriver-definite.ngrok-free.dev/api/v1`
  (túnel ngrok fixo — **trocar para o host real em produção**, idealmente via variável de
  ambiente `NEXT_PUBLIC_API_URL`).
- Injeta `Content-Type: application/json` e `ngrok-skip-browser-warning: true`.
- Anexa `Authorization: Bearer <token>` se houver `access_token` no `localStorage`
  (preparado para autenticação futura — o backend ainda não exige auth).
- Trata erros lançando uma classe `APIError` (com `status` e `data`), e retorna `null` em
  respostas `204 No Content`.

```mermaid
flowchart LR
    P["Página / componente<br/>(use client)"] --> F["fetchAPI()"]
    F -->|"fetch + headers"| API["Backend /api/v1"]
    API -->|"JSON"| F --> P
    F -.->|"!response.ok"| E["throw APIError"]
```

---

## 3. Telas principais

| Rota | Função |
|------|--------|
| `/` | Home (ainda o template inicial do Next.js). |
| `/hardware` | Lista de perfis de hardware (visões grid/lista); consome `GET /hardware-profiles/`. |
| `/hardware/novo` | Formulário de criação de perfil; usa `GET /host-info/` para mostrar limites e `POST /hardware-profiles/`. |
| `/hardware/[id]` | Detalhe/edição/exclusão de um perfil. |
| `/benchmarks` | Lista de benchmarks com progresso por card; cruza `modelos`, `hardware-profiles` e `progresso/`. |
| `/benchmarks/novo` | Assistente de criação (modelos, perfis, prompts, parâmetros, N). |
| `/benchmarks/[id]` | Detalhe: configuração, **botão executar**, progresso (polling) e resultados agregados. |

O layout raiz (`layout.tsx`) envolve tudo com `SidebarProvider`, `TooltipProvider`,
`ThemeProvider` (tema escuro por padrão) e `Toaster` (sonner). A navegação lateral
(`app-sidebar.tsx`) tem os itens **Hardware Profiles** e **Benchmarks**.

---

## 4. Padrões de UI

- **Componentes**: shadcn/ui sobre Radix (`components/ui/*`) — button, card, dialog, table,
  select, popover, sheet, sidebar, skeleton, tooltip, etc.
- **Estilo**: Tailwind CSS v4; utilitário `cn()` (clsx + tailwind-merge) para compor classes.
- **Animações**: framer-motion (transições de lista, sidebar).
- **Feedback**: toasts via sonner; skeletons durante carregamento.
- **Tema**: next-themes com alternância claro/escuro (`theme-toggle.tsx`).
- **React Compiler** habilitado (`next.config.ts`) — otimização automática de re-render.

---

## 5. Como rodar

```bash
cd Frontend
npm install
npm run dev      # http://localhost:3000
```

Scripts (`package.json`): `dev`, `build`, `start`, `lint`.

> Para apontar o frontend para um backend local, ajuste `BASE_URL` em `src/lib/api.ts`
> (ex.: `http://localhost:8000/api/v1`) e garanta que a origem `http://localhost:3000`
> esteja em `DJANGO_CORS_ALLOWED_ORIGINS` no backend (já é padrão).
