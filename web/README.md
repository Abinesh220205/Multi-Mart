# MultiMart — multi-tenant e-commerce platform

FastAPI + PostgreSQL + Redis backend and a React + TypeScript frontend. Many independent stores share one database; each store has its own logo, banner, storefront look, nested categories, products, customers, orders and staff.

| Role | Where | Can |
|---|---|---|
| Super admin | `/admin` | approve/suspend stores, plans & billing, all users, platform analytics, audit log |
| Store owner | `/dashboard` | everything in their store: products, orders, inventory, customers, coupons, staff, settings, subscription |
| Store staff | `/dashboard` | only what the owner granted (default: assigned orders, products, inventory read/write, customers) |
| Customer | `/store/<slug>` | browse, cart, checkout (Razorpay or COD), orders, returns, wishlist, reviews, addresses |

## Quick start (Docker)

```bash
cp .env.example .env
docker compose up --build
docker compose exec backend python -m app.seed      # demo stores, products, orders
```

* App: http://localhost:8080  (nginx serves the React build and proxies `/api` + `/uploads`)
* Swagger UI: http://localhost:8000/docs (development only)

Demo logins (after seeding). Stores: `fashion`, `electronics`, `grocery`, `furniture` (and a pending one, `bloom`).

| Who | Email | Password | Opens |
|---|---|---|---|
| Platform admin | `admin@platform.test` | `Admin@12345` | `/admin` |
| Store owner | `owner@fashion.test`, `owner@electronics.test`, `owner@grocery.test`, `owner@furniture.test` | `Passw0rd!123` | `/dashboard` |
| Store staff | `staff@fashion.test`, `staff@electronics.test`, `staff@grocery.test`, `staff@furniture.test` | `Passw0rd!123` | `/dashboard` |
| Customer | `customer1@fashion.test` … `customer10@fashion.test` (same for the other stores) | `Passw0rd!123` | `/store/<slug>` |
| Owner of the pending store | `owner@pending.test` | `Passw0rd!123` | approve it first as admin |

Customers sign in on the store's own page (`/store/fashion/login`); a customer only works in their own store.
To start from a clean database: drop and recreate `commerce`, then run `alembic upgrade head` and `python -m app.seed` again.

Storefront of a store: `http://localhost:8080/store/fashion`. The seed also leaves a *pending* store (`bloom`) for the admin approval flow.

## Local development (without Docker)

```bash
# backend  (Python 3.12)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg2://commerce:commerce@localhost:5432/commerce SECRET_KEY=dev-secret-key-at-least-32-characters-long
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload          # http://localhost:8000

# frontend  (Node 20+)
cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api to :8000
npm run typecheck                           # tsc --noEmit
```

Tests (SQLite in memory, no services needed): `cd backend && pytest`

## Branding, logos and storefront looks

* The platform is **MultiMart** (logo in `frontend/src/components/brand/Logo.tsx` and `frontend/public/favicon.svg`).
* Store owners upload their **store logo**, a **home-page banner** and a **category image** (for every category and sub-category) in the dashboard. Files are stored untouched (no recompression), up to 8 MB (`MAX_UPLOAD_MB`), PNG/JPG/WebP/GIF, content-checked, in the store's own folder.
* Each store picks a **storefront look** under *Settings → Storefront*: Classic, Boutique, Tech Dark, Fresh Market or Warm Home. The look changes the header, home page, product cards, colours and typography.
* Categories can be nested to any depth (*Categories → Parent category*). The storefront shows them as a hover menu, tiles and a filter tree.
* A **Log out** button is shown on every page once signed in (dashboards, storefront header, customer account).

## How tenant isolation works

Tenant is **never** read from a request body or query string.

1. **Resolution** – owners/staff: from their membership; customers: from the store they sign in to (`X-Tenant-Slug`, `<slug>.BASE_DOMAIN` or a custom domain) and the token's `tid` must match; a conflicting hint is `403`.
2. **ORM guard** – a `do_orm_execute` listener adds `tenant_id = :current` to every query on tenant-scoped models. A session with no tenant bound sees *nothing* (fail closed).
3. **Write guard** – a `before_flush` listener stamps `tenant_id` on new rows and raises on a mismatch or a change.
4. **Repositories** also filter explicitly (defence in depth). Another tenant's ids return `404`.
5. **Background jobs** run through `run_in_tenant`, which opens its own tenant-bound session.

`tests/test_tenant_isolation.py` attacks all of this at API level and ORM level.

## Money, stock and payments

* Prices, discounts, tax and shipping are computed **server-side** with `Decimal`; the client only displays strings.
* Stock has `on_hand` and `reserved` with DB CHECK constraints, row locks (`FOR UPDATE`, sorted) and a `stock_movements` ledger → no overselling under concurrency.
* COD orders confirm immediately. Online orders reserve stock for 30 minutes (`PENDING_ORDER_TTL_MINUTES`); unpaid ones are expired and released by a periodic job.
* An order is marked paid only after the HMAC signature is valid **and** the gateway confirms the payment amount/status, or via a signed webhook (idempotent through a unique `webhook_events` row). Refunds require a cancelled/returned order.
* Without Razorpay keys (and `ENV != production`) a **mock gateway** simulates the Checkout window so the full flow works offline. Tenants can store their own Razorpay keys (Fernet-encrypted) under *Settings → Payments*. Keep `WEB_CONCURRENCY=1` while the mock is active (its state is in-process).

## Layout

```
backend/app/core         config, db, security, tenant context, permissions
backend/app/models       27+ SQLAlchemy 2.0 models
backend/app/repositories data access (tenant-aware)
backend/app/services     business logic (orders, payments, inventory, pricing, …)
backend/app/api/v1       thin FastAPI routers      → docs/API.md lists every endpoint
backend/alembic          migrations
backend/tests            pytest suite
frontend/src             pages/{admin,tenant,storefront,customer,auth}, layouts, components, hooks, services
```

## Notes

* `alembic/versions/0001_initial_schema.py` builds the baseline with `Base.metadata.create_all`. Make later changes with `alembic revision --autogenerate`.
* Emails are sent through SMTP when configured, otherwise written to the backend log (useful for reset/verify links in development).
* Production: set `ENV=production`, a random `SECRET_KEY`, real `POSTGRES_PASSWORD`, `RAZORPAY_*`, `SUPERADMIN_PASSWORD`; terminate TLS in front of nginx.
