# API reference

Generated from the routers in `backend/app/api/v1/`. Interactive docs (Swagger UI) are served at `/docs` when `ENV != production`.

## Conventions

* Base path `/api/v1`. JSON in/out. Money is a **string** (`"1299.00"`); never a float. Datetimes are ISO-8601 UTC.
* `Authorization: Bearer <access token>` (15 min). `POST /auth/refresh` with `{refresh_token}` rotates the refresh token; re-using an old one revokes the whole token family.
* **Tenant is never taken from the body or query.** Owners/staff: from their membership. Customers: from the store they sign in to (`X-Tenant-Slug` header, `<slug>.BASE_DOMAIN`, or a custom domain) and must match the token. A conflicting hint returns `403 tenant_mismatch`. Another tenant's resource ids always return `404`.
* Errors: `{"error": {"code": "...", "message": "...", "details": null | [...]}}`. `422 validation_error` details are `[{field, message}]`; `409 insufficient_stock`; `402 plan_limit_exceeded`.
* Lists: `?page=1&page_size=20` (max 100) → `{items, total, page, page_size, pages}`.
* `POST /orders` accepts an `Idempotency-Key` header so retries never create duplicate orders.


## admin

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/admin/tenants` | super admin |  |
| GET | `/api/v1/admin/tenants/{tenant_id}` | super admin |  |
| PATCH | `/api/v1/admin/tenants/{tenant_id}/status` | super admin | Approve (`active`) or suspend (`suspended`) a store. Suspended stores lose storefront and dashboard access. |
| GET | `/api/v1/admin/analytics` | super admin |  |
| GET | `/api/v1/admin/plans` | super admin |  |
| POST | `/api/v1/admin/plans` | super admin |  |
| PATCH | `/api/v1/admin/plans/{plan_id}` | super admin |  |
| GET | `/api/v1/admin/subscriptions` | super admin |  |
| GET | `/api/v1/admin/subscription-payments` | super admin |  |
| PATCH | `/api/v1/admin/subscription-payments/{payment_id}` | super admin |  |
| GET | `/api/v1/admin/users` | super admin |  |
| POST | `/api/v1/admin/users` | super admin |  |
| PATCH | `/api/v1/admin/users/{user_id}` | super admin |  |
| GET | `/api/v1/admin/settings` | super admin |  |
| PUT | `/api/v1/admin/settings` | super admin |  |
| GET | `/api/v1/admin/audit-logs` | super admin |  |

## analytics

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/analytics/overview` | perm: analytics:read |  |
| GET | `/api/v1/analytics/sales` | perm: analytics:read | `daily` returns `span` days, `monthly` returns `span` months (max 36). |
| GET | `/api/v1/analytics/products` | perm: analytics:read |  |

## auth

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/api/v1/auth/register` | public | Register a shopper (store taken from X-Tenant-Slug/host) or a business owner (account_type=owner). |
| POST | `/api/v1/auth/login` | public |  |
| POST | `/api/v1/auth/refresh` | public | Rotates the refresh token: the presented token is revoked and a new one issued; replays revoke the whole family. |
| POST | `/api/v1/auth/logout` | public |  |
| POST | `/api/v1/auth/forgot-password` | public |  |
| POST | `/api/v1/auth/reset-password` | public |  |
| POST | `/api/v1/auth/verify-email` | public |  |
| POST | `/api/v1/auth/resend-verification` | signed in |  |
| GET | `/api/v1/auth/me` | signed in |  |
| PATCH | `/api/v1/auth/me` | signed in |  |
| POST | `/api/v1/auth/change-password` | signed in |  |

## cart

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/cart` | customer | Totals (subtotal, discount, tax, shipping, total) are always computed on the server. |
| DELETE | `/api/v1/cart` | customer |  |
| POST | `/api/v1/cart/items` | customer |  |
| PATCH | `/api/v1/cart/items/{item_id}` | customer |  |
| DELETE | `/api/v1/cart/items/{item_id}` | customer |  |
| POST | `/api/v1/cart/coupon` | customer |  |
| DELETE | `/api/v1/cart/coupon` | customer |  |

## categories

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/categories` | public / any signed-in |  |
| POST | `/api/v1/categories` | perm: categories:manage |  |
| PATCH | `/api/v1/categories/{category_id}` | perm: categories:manage |  |
| DELETE | `/api/v1/categories/{category_id}` | perm: categories:manage |  |

## coupons

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/coupons` | perm: coupons:manage |  |
| POST | `/api/v1/coupons` | perm: coupons:manage |  |
| GET | `/api/v1/coupons/{coupon_id}` | perm: coupons:manage |  |
| PATCH | `/api/v1/coupons/{coupon_id}` | perm: coupons:manage |  |
| DELETE | `/api/v1/coupons/{coupon_id}` | perm: coupons:manage |  |

## customers

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/customers/me` | customer |  |
| PATCH | `/api/v1/customers/me` | customer |  |
| GET | `/api/v1/customers/me/addresses` | customer |  |
| POST | `/api/v1/customers/me/addresses` | customer |  |
| PATCH | `/api/v1/customers/me/addresses/{address_id}` | customer |  |
| DELETE | `/api/v1/customers/me/addresses/{address_id}` | customer |  |
| GET | `/api/v1/wishlist` | customer |  |
| POST | `/api/v1/wishlist/{product_id}` | customer |  |
| DELETE | `/api/v1/wishlist/{product_id}` | customer |  |
| GET | `/api/v1/customers` | perm: customers:read |  |
| GET | `/api/v1/customers/{customer_id}` | perm: customers:read |  |
| PATCH | `/api/v1/customers/{customer_id}` | perm: customers:manage |  |

## inventory

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/inventory` | perm: inventory:read |  |
| GET | `/api/v1/inventory/movements` | perm: inventory:read |  |
| GET | `/api/v1/inventory/{product_id}` | perm: inventory:read |  |
| PATCH | `/api/v1/inventory/{product_id}` | perm: inventory:write | Adjust by delta (`quantity_change`) or absolute value (`set_quantity`); every change is written to the ledger. |

## notifications

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/notifications` | signed in |  |
| GET | `/api/v1/notifications/unread-count` | signed in |  |
| POST | `/api/v1/notifications/read-all` | signed in |  |
| PATCH | `/api/v1/notifications/{notification_id}/read` | signed in |  |

## orders

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/api/v1/orders` | customer | Checkout from the server-side cart. Prices/totals are recomputed here; send an `Idempotency-Key` to make retries safe. |
| GET | `/api/v1/orders` | signed in | Customers see their own orders; staff see all (orders:read) or only assigned ones (orders:read_assigned). |
| GET | `/api/v1/orders/{order_id}` | signed in |  |
| GET | `/api/v1/orders/{order_id}/tracking` | signed in |  |
| PATCH | `/api/v1/orders/{order_id}/status` | perm: orders:update |  |
| PATCH | `/api/v1/orders/{order_id}/assign` | perm: orders:assign |  |
| POST | `/api/v1/orders/{order_id}/cancel` | customer |  |
| POST | `/api/v1/orders/{order_id}/return` | customer |  |

## payments

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/api/v1/payments/create-order` | customer | Creates (or reuses) the Razorpay order for one of the caller's pending orders. |
| POST | `/api/v1/payments/verify` | customer | Verifies the signature AND confirms the capture with the gateway before the order is marked paid. |
| POST | `/api/v1/payments/mock/pay` | customer | Local-development stand-in for Razorpay Checkout (only works while the mock gateway is active). |
| POST | `/api/v1/payments/webhook/{tenant_slug}` | public | Public endpoint called by Razorpay. The tenant comes from the URL; authenticity from the HMAC signature. |
| GET | `/api/v1/payments` | signed in |  |
| POST | `/api/v1/payments/orders/{order_id}/refund` | perm: orders:refund |  |

## products

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/products` | public / any signed-in | Storefront visitors/customers see active products; staff with products:read also see drafts/archived. |
| POST | `/api/v1/products` | perm: products:write |  |
| GET | `/api/v1/products/slug/{slug}` | public / any signed-in |  |
| GET | `/api/v1/products/{product_id}` | public / any signed-in |  |
| PATCH | `/api/v1/products/{product_id}` | perm: products:write |  |
| DELETE | `/api/v1/products/{product_id}` | perm: products:write |  |
| POST | `/api/v1/products/{product_id}/images` | perm: products:write | Multipart upload. Size-limited and content-sniffed; the client filename/content-type are never trusted. |
| POST | `/api/v1/products/{product_id}/images/url` | perm: products:write |  |
| DELETE | `/api/v1/products/{product_id}/images/{image_id}` | perm: products:write |  |
| POST | `/api/v1/products/{product_id}/variants` | perm: products:write |  |
| PATCH | `/api/v1/products/{product_id}/variants/{variant_id}` | perm: products:write |  |
| DELETE | `/api/v1/products/{product_id}/variants/{variant_id}` | perm: products:write |  |

## reviews

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/products/{product_id}/reviews` | public / any signed-in |  |
| POST | `/api/v1/products/{product_id}/reviews` | customer | Only customers with a delivered order containing the product may review it (one review per product). |
| PATCH | `/api/v1/reviews/{review_id}/visibility` | perm: reviews:moderate |  |

## subscriptions

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/v1/subscriptions/plans` | public | Public price list shown on the signup page. |
| GET | `/api/v1/subscriptions/me` | owner |  |
| POST | `/api/v1/subscriptions/me` | owner | Switch plan. Paid plans create a pending invoice that the platform admin marks as paid. |
| GET | `/api/v1/subscriptions/me/payments` | owner |  |

## tenants

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/api/v1/tenants` | signed in | Create the caller's store. The caller becomes its owner; the store starts in `pending` until approved. |
| GET | `/api/v1/tenants/public` | public (store via header/host) | Public storefront profile of the store identified by host / X-Tenant-Slug. |
| GET | `/api/v1/tenants/directory` | public | Public list of active stores for the platform landing page (no tenant context, no private fields). |
| GET | `/api/v1/tenants/me` | signed in |  |
| PATCH | `/api/v1/tenants/me` | perm: settings:manage |  |
| GET | `/api/v1/tenants/me/payment-settings` | perm: settings:manage |  |
| PUT | `/api/v1/tenants/me/payment-settings` | perm: settings:manage |  |
| GET | `/api/v1/tenants/me/employees` | perm: employees:manage |  |
| POST | `/api/v1/tenants/me/employees` | perm: employees:manage |  |
| PATCH | `/api/v1/tenants/me/employees/{member_id}` | perm: employees:manage |  |
| DELETE | `/api/v1/tenants/me/employees/{member_id}` | perm: employees:manage |  |
| GET | `/api/v1/tenants/me/audit-logs` | perm: audit:read |  |

## Uploads

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/uploads/image` | multipart `file`; store member with settings, category or product permission; returns `{url}`. Use the URL as `logo_url`, `storefront.banner_url` or a category `image_url`. |

`PATCH /tenants/me` accepts `storefront.layout` (`classic`, `boutique`, `tech`, `fresh`, `home`) and `storefront.banner_url`.
