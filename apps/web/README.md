# RevDesk Web (`apps/web`)

Next.js App Router frontend for RevDesk, built with React, TypeScript (`strict: true`), Tailwind CSS, shadcn/ui, TanStack Query, React Hook Form, Zod, and `@supabase/ssr`.

## Prerequisites

- **Node.js** LTS (v20+ / v24+ tested)
- **pnpm** (v10+ / v12+ matching `packageManager` in `package.json`)

Install `pnpm` if missing:

```powershell
# Windows (via corepack or npm)
corepack enable
# or:
npm install -g pnpm
```

## Bootstrap reference & architecture notes

Originally bootstrapped with:

```bash
pnpm create next-app@latest apps/web --typescript --tailwind --eslint --app --src-dir --import-alias "@/*"
cd apps/web
pnpm add @supabase/ssr @supabase/supabase-js zod react-hook-form @hookform/resolvers @tanstack/react-query lucide-react
pnpm dlx shadcn@latest init
```

Use the Next.js App Router. Prefer Server Components for route shells and initial read-only data, and Client Components only for interaction, browser APIs, or local state. Do not put backend authorization only in layouts or UI guards; FastAPI remains the authority for business data access.

Use `@supabase/ssr` with cookie-aware server and browser clients. Avoid deprecated auth-helper packages. Do not expose Supabase secret keys or the backend database URL through any `NEXT_PUBLIC_` variable. See the official Next.js and Supabase references in `docs/14-references.md`.

## Current M0 structure & planned CRM layout

M0 establishes the foundational shell, typed API client, Zod environment validation, Supabase client helpers, and live system status page:

```text
src/
├── app/
│   ├── globals.css
│   ├── layout.tsx               # Root layout with QueryProvider & AppShell
│   └── page.tsx                 # Branded landing & M0 system status page
├── components/
│   ├── data-display/
│   │   └── status-badge.tsx
│   ├── layout/
│   │   └── app-shell.tsx
│   ├── providers/
│   │   └── query-provider.tsx
│   └── ui/
│       ├── badge.tsx
│       ├── button.tsx
│       └── card.tsx
├── features/
│   └── system-status/           # M0 live backend health/env status panel
├── lib/
│   ├── api-client/              # Typed fetch client + health queries
│   ├── supabase/                # @supabase/ssr browser/server helpers (used in M1+)
│   ├── utils/                   # cn() helper
│   └── validation/              # Zod public env validation
└── types/                       # Shared API & health response types
```

Planned M1+ routes and feature modules (do not implement before their respective milestones):

```text
src/
├── app/
│   ├── (auth)/                  # M1 Supabase Auth routes
│   ├── (app)/[workspaceSlug]/   # M1+ workspace-scoped CRM routes
│   │   ├── dashboard/
│   │   ├── leads/
│   │   ├── contacts/
│   │   ├── companies/
│   │   ├── deals/
│   │   ├── tasks/
│   │   └── settings/
│   └── api/                     # Only BFF/callback routes if genuinely required
└── features/
    ├── auth/
    ├── workspaces/
    ├── leads/
    ├── contacts/
    ├── companies/
    ├── deals/
    ├── tasks/
    ├── analytics/
    └── ai-assistant/
```

## Environment setup

Copy `apps/web/.env.example` to `apps/web/.env.local` (or configure the root `.env` if launching via a process runner that loads it):

```powershell
Copy-Item .env.example .env.local
```

- **Active in M0:** `NEXT_PUBLIC_API_BASE_URL` (defaults to `http://localhost:8000` if unset).
- **Optional until M1:** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`. The public landing/status page renders and builds without Supabase credentials.
- **Security rule:** Never place `SUPABASE_SECRET_KEY`, `DATABASE_URL`, or `AI_API_KEY` into any `NEXT_PUBLIC_` variable.

## Local commands

Run all commands from `apps/web`:

```powershell
# Install dependencies from pnpm-lock.yaml
pnpm install --frozen-lockfile

# Start local development server (http://localhost:3000)
pnpm dev

# Quality checks
pnpm lint
pnpm typecheck
pnpm format:check

# Auto-format code with Prettier
pnpm format

# Production build & local production server
pnpm build
pnpm start
```

## Troubleshooting (Windows & pnpm)

- **PowerShell script execution policy blocks `pnpm.ps1`:** Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or invoke `pnpm.cmd`.
- **Network / TLS resets to `registry.npmjs.org`:** If `pnpm` fails to verify package manager versions or fetch metadata behind a restrictive network, test connectivity or pass `--config.manage-package-manager-versions=false --config.verify-deps-before-run=false` when running local scripts after install.
- **Live System Status shows FastAPI Offline:** Ensure the backend is running on `http://localhost:8000` (`apps/api`) and `WEB_ORIGIN` includes `http://localhost:3000`.
