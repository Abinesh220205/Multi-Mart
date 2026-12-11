"""Import every model so metadata is complete for Alembic and create_all()."""
from app.models.audit import AuditLog
from app.models.category import Category
from app.models.coupon import Coupon, CouponProduct, CouponUsage
from app.models.customer import Address, Customer, Wishlist, WishlistItem
from app.models.inventory import Inventory, StockMovement
from app.models.notification import Notification
from app.models.order import Cart, CartItem, Order, OrderItem, OrderStatusHistory, Shipment
from app.models.payment import Payment, WebhookEvent
from app.models.product import Product, ProductImage, ProductVariant
from app.models.review import Review
from app.models.subscription import Subscription, SubscriptionPayment, SubscriptionPlan
from app.models.tenant import PlatformSetting, Permission, Role, Tenant, TenantMember, role_permissions
from app.models.user import EmailToken, RefreshToken, User

__all__ = [
    "Address", "AuditLog", "Cart", "CartItem", "Category", "Coupon", "CouponProduct", "CouponUsage", "Customer",
    "EmailToken", "Inventory", "Notification", "Order", "OrderItem", "OrderStatusHistory", "Payment",
    "Permission", "PlatformSetting", "Product", "ProductImage", "ProductVariant", "RefreshToken", "Review", "Role",
    "Shipment", "StockMovement", "Subscription", "SubscriptionPayment", "SubscriptionPlan", "Tenant",
    "TenantMember", "User", "WebhookEvent", "Wishlist", "WishlistItem", "role_permissions",
]
