"""RBAC definitions. Owners implicitly hold every tenant permission; staff get a default set plus per-member extras."""
from __future__ import annotations

PRODUCTS_READ = "products:read"
PRODUCTS_WRITE = "products:write"
CATEGORIES_MANAGE = "categories:manage"
INVENTORY_READ = "inventory:read"
INVENTORY_WRITE = "inventory:write"
ORDERS_READ = "orders:read"  # all orders
ORDERS_READ_ASSIGNED = "orders:read_assigned"
ORDERS_UPDATE = "orders:update"
ORDERS_ASSIGN = "orders:assign"
ORDERS_REFUND = "orders:refund"
CUSTOMERS_READ = "customers:read"
CUSTOMERS_MANAGE = "customers:manage"
COUPONS_MANAGE = "coupons:manage"
ANALYTICS_READ = "analytics:read"
SETTINGS_MANAGE = "settings:manage"
EMPLOYEES_MANAGE = "employees:manage"
REVIEWS_MODERATE = "reviews:moderate"
AUDIT_READ = "audit:read"

PERMISSION_DESCRIPTIONS: dict[str, str] = {
    PRODUCTS_READ: "View products",
    PRODUCTS_WRITE: "Create, edit and delete products",
    CATEGORIES_MANAGE: "Manage categories",
    INVENTORY_READ: "View inventory",
    INVENTORY_WRITE: "Adjust inventory",
    ORDERS_READ: "View all orders",
    ORDERS_READ_ASSIGNED: "View orders assigned to me",
    ORDERS_UPDATE: "Update order status",
    ORDERS_ASSIGN: "Assign orders to staff",
    ORDERS_REFUND: "Refund payments",
    CUSTOMERS_READ: "View customers",
    CUSTOMERS_MANAGE: "Manage customer accounts",
    COUPONS_MANAGE: "Manage coupons",
    ANALYTICS_READ: "View analytics",
    SETTINGS_MANAGE: "Manage store settings",
    EMPLOYEES_MANAGE: "Manage employees",
    REVIEWS_MODERATE: "Moderate reviews",
    AUDIT_READ: "View audit log",
}

ALL_TENANT_PERMISSIONS = list(PERMISSION_DESCRIPTIONS)

STAFF_DEFAULT_PERMISSIONS = [
    PRODUCTS_READ,
    ORDERS_READ_ASSIGNED,
    ORDERS_UPDATE,
    INVENTORY_READ,
    INVENTORY_WRITE,
    CUSTOMERS_READ,
]

SYSTEM_ROLES: dict[str, tuple[str, list[str]]] = {
    "owner": ("Store owner: full access", ALL_TENANT_PERMISSIONS),
    "staff": ("Store employee: limited access", STAFF_DEFAULT_PERMISSIONS),
}

# Permissions a store owner may grant to individual staff members.
GRANTABLE_PERMISSIONS = set(ALL_TENANT_PERMISSIONS) - {EMPLOYEES_MANAGE, SETTINGS_MANAGE}

ORDER_STATUSES = [
    "PENDING",
    "CONFIRMED",
    "PROCESSING",
    "SHIPPED",
    "DELIVERED",
    "CANCELLED",
    "RETURN_REQUESTED",
    "RETURNED",
    "REFUNDED",
]
