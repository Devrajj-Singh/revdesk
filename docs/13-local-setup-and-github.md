# 13 — GitHub and Local Setup Checklist

## Suggested repository settings

- Repository name: `revdesk`.
- Description: `Multi-tenant B2B CRM and revenue operations SaaS with AI-assisted lead workflows, sales pipelines, analytics, and integrations.`
- Suggested topics: `nextjs`, `react`, `typescript`, `fastapi`, `python`, `postgresql`, `supabase`, `crm`, `saas`, `ai-integration`, `b2b`.
- Keep private while credentials, experimental work, and demo data are being configured. Make it public only after secret scanning, license decision, synthetic-data review, and README cleanup.
- Do not add a license until choosing the intended reuse rights.

## First GitHub push

After extracting this starter pack:

```bash
cd revdesk
 git init
 git add .
 git commit -m "docs: establish RevDesk product and architecture baseline"
 git branch -M main
 git remote add origin https://github.com/<YOUR-USERNAME>/revdesk.git
 git push -u origin main
```

If the GitHub repo was created with a README or license, reconcile it before pushing rather than force-pushing over it.

## Local bootstrap order

1. Install Git, Node.js LTS, pnpm, Python, and uv.
2. Create the Next.js app using `apps/web/README.md`.
3. Create the FastAPI app using `apps/api/README.md`.
4. Create a Supabase development project or local Supabase environment.
5. Configure `.env` from `.env.example`; never commit `.env`.
6. Apply migrations to a disposable development database.
7. Configure Supabase Auth redirect URLs for local web and deployed preview.
8. Start API and web, then verify health and sign-in.

## GitHub Projects board

Use a Kanban board with: `Backlog`, `Ready`, `In Progress`, `Review`, `Blocked`, `Done`. Group views by Milestone and Area. Add priority, size, milestone, and target release fields.

## Branch protection

Before active development with collaborators, protect `main`: require pull requests, passing CI, resolved conversations, and no force pushes. For solo development, still use pull requests for security-sensitive or schema changes to preserve review history.
