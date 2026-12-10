# Web application bootstrap

Create the frontend after the repository is created:

```bash
pnpm create next-app@latest apps/web --typescript --tailwind --eslint --app --src-dir --import-alias "@/*"
cd apps/web
pnpm add @supabase/ssr @supabase/supabase-js zod react-hook-form @hookform/resolvers @tanstack/react-query lucide-react
pnpm dlx shadcn@latest init
```

Use the Next.js App Router. Prefer Server Components for route shells and initial read-only data, and Client Components only for interaction, browser APIs, or local state. Do not put backend authorization only in layouts or UI guards; FastAPI remains the authority for business data access.

Suggested source organization:

```text
src/
├── app/
│   ├── (auth)/
│   ├── (app)/
│   │   └── [workspaceSlug]/
│   │       ├── dashboard/
│   │       ├── leads/
│   │       ├── contacts/
│   │       ├── companies/
│   │       ├── deals/
│   │       ├── tasks/
│   │       └── settings/
│   └── api/                 # Only BFF/callback routes if genuinely required
├── components/
│   ├── ui/
│   ├── layout/
│   └── data-display/
├── features/
│   ├── auth/
│   ├── workspaces/
│   ├── leads/
│   ├── contacts/
│   ├── companies/
│   ├── deals/
│   ├── tasks/
│   ├── analytics/
│   └── ai-assistant/
├── lib/
│   ├── api-client/
│   ├── supabase/
│   ├── validation/
│   └── utils/
└── types/
```

Use `@supabase/ssr` with cookie-aware server and browser clients. Avoid deprecated auth-helper packages. Do not expose Supabase secret keys or the backend database URL through any `NEXT_PUBLIC_` variable. See the official Next.js and Supabase references in `docs/14-references.md`.
