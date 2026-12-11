# E-commerce SaaS frontend

React 18 + TypeScript + Vite + Tailwind + Radix (shadcn-style) + TanStack Query + React Hook Form/Zod + Recharts.

## Run
```
cp .env.example .env
npm install
npm run dev      # http://localhost:5173 (proxies /api and /uploads to http://localhost:8000)
npm run build    # type-check + production build into dist/
```

## Areas
* `/` landing, `/login`, `/register`, password/verify flows
* `/admin/*` platform super admin
* `/dashboard/*` store owner / staff (permission-filtered menu)
* `/store/:slug/*` storefront, `/store/:slug/account/*` customer account

## Notes
* Money values are strings from the API and are only formatted for display; totals are never computed client-side.
* Tokens live in localStorage; access tokens are refreshed once (single-flight) on `token_expired`.
* Storefront requests carry `X-Tenant-Slug`; dashboard requests rely on the tenant inside the token.
* Docker: `docker build -t shop-frontend .` (nginx serves the SPA and proxies `/api`, `/uploads` to host `backend:8000`).
