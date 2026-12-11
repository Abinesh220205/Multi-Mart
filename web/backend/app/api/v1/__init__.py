from fastapi import APIRouter

from app.api.v1 import (
    admin,
    analytics,
    auth,
    cart,
    categories,
    coupons,
    customers,
    inventory,
    notifications,
    orders,
    payments,
    products,
    reviews,
    subscriptions,
    tenants,
    uploads,
)

api_router = APIRouter()
for module in (auth, tenants, products, categories, cart, orders, payments, customers, inventory, coupons, reviews,
               analytics, notifications, subscriptions, admin, uploads):
    api_router.include_router(module.router)
