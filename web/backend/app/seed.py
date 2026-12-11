"""Realistic multi-tenant demo data.  Run:  python -m app.seed   (idempotent: skips if the demo stores exist)

All demo users share the password  Passw0rd!123  (platform admin: Admin@12345).
"""
from __future__ import annotations

import random
import secrets
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.bootstrap import init_platform
from app.core.database import SessionLocal, utcnow
from app.core.security import hash_password, slugify
from app.core.tenant import unscoped
from app.models import (
    Address, Category, Coupon, CouponUsage, Customer, Inventory, Order, OrderItem, OrderStatusHistory, Product, ProductImage,
    ProductVariant, Review, Role, Shipment, StockMovement, Subscription, SubscriptionPayment, SubscriptionPlan, Tenant,
    TenantMember, User,
)
from app.services.pricing import compute_totals, price_line, q

PASSWORD = "Passw0rd!123"
ADMIN_EMAIL, ADMIN_PASSWORD = "admin@platform.test", "Admin@12345"

STORES = [
    dict(slug="fashion", layout="boutique", name="Urban Thread Fashion", plan="growth", tax="5", ship="49", free=Decimal("1999"), color="#db2777",
         tagline="Everyday styles, made to move", cats={
             "Men": [("Classic Oxford Shirt", 1799, 10, ["S", "M", "L", "XL"]), ("Slim Fit Chinos", 2299, 0, ["30", "32", "34"]), ("Denim Jacket", 3499, 15, ["M", "L"])],
             "Women": [("Floral Wrap Dress", 2799, 20, ["S", "M", "L"]), ("High-Rise Jeans", 2499, 0, ["26", "28", "30"]), ("Linen Blazer", 3999, 10, ["S", "M"])],
             "Accessories": [("Leather Belt", 999, 0, []), ("Canvas Tote Bag", 849, 5, [])]}),
    dict(slug="electronics", layout="tech", name="VoltBox Electronics", plan="pro", tax="18", ship="99", free=Decimal("4999"), color="#2563eb",
         tagline="Gadgets for the way you live", cats={
             "Audio": [("Wireless Earbuds Pro", 4999, 20, []), ("Studio Headphones", 8999, 10, []), ("Bluetooth Speaker Mini", 2499, 0, [])],
             "Computing": [("Mechanical Keyboard", 5499, 0, ["Red", "Brown"]), ("USB-C Hub 8-in-1", 3299, 5, []), ("27in 4K Monitor", 28999, 8, [])],
             "Smart Home": [("Smart Plug (2 pack)", 1499, 0, []), ("Wi-Fi Video Doorbell", 6999, 12, [])]}),
    dict(slug="grocery", layout="fresh", name="FreshNest Grocery", plan="starter", tax="0", ship="30", free=Decimal("499"), color="#16a34a",
         tagline="Farm-fresh, delivered daily", cats={
             "Fruits & Vegetables": [("Organic Bananas (1 kg)", 79, 0, []), ("Fresh Spinach Bunch", 35, 0, []), ("Alphonso Mangoes (1 kg)", 349, 10, [])],
             "Dairy & Eggs": [("Farm Eggs (12)", 120, 0, []), ("Full Cream Milk (1 L)", 68, 0, []), ("Greek Yogurt 400 g", 140, 5, [])],
             "Pantry": [("Basmati Rice (5 kg)", 799, 8, []), ("Cold-Pressed Olive Oil 1 L", 899, 12, [])]}),
    dict(slug="furniture", layout="home", name="Oakline Furniture", plan="growth", tax="18", ship="499", free=Decimal("15000"), color="#b45309",
         tagline="Timeless pieces for modern homes", cats={
             "Living Room": [("3-Seater Fabric Sofa", 32999, 10, ["Grey", "Beige"]), ("Oak Coffee Table", 8999, 0, []), ("Floor Lamp Arc", 4299, 15, [])],
             "Bedroom": [("Queen Size Bed Frame", 24999, 5, []), ("Bedside Table", 3999, 0, []), ("Wardrobe 3-Door", 29999, 12, [])],
             "Office": [("Ergonomic Desk Chair", 11999, 10, []), ("Standing Desk", 17999, 0, [])]}),
]
SUBS = {
    "Men": ["Shirts", "Trousers & Jackets"], "Women": ["Dresses", "Denim & Tailoring"], "Accessories": ["Bags", "Belts"],
    "Audio": ["Earbuds", "Headphones & Speakers"], "Computing": ["Peripherals", "Displays & Hubs"], "Smart Home": ["Plugs", "Security"],
    "Fruits & Vegetables": ["Fruits", "Vegetables"], "Dairy & Eggs": ["Dairy", "Eggs"], "Pantry": ["Grains", "Oils"],
    "Living Room": ["Seating", "Tables & Lighting"], "Bedroom": ["Beds", "Storage"], "Office": ["Chairs", "Desks"],
}
FIRST = ["Aarav", "Diya", "Vihaan", "Anaya", "Rohan", "Meera", "Karan", "Isha", "Arjun", "Nisha", "Kabir", "Tara", "Dev", "Riya", "Sameer"]
LAST = ["Sharma", "Patel", "Iyer", "Reddy", "Khan", "Mehta", "Nair", "Singh", "Das", "Gupta"]
CITIES = [("Mumbai", "Maharashtra", "400001"), ("Bengaluru", "Karnataka", "560001"), ("Chennai", "Tamil Nadu", "600001"),
          ("Delhi", "Delhi", "110001"), ("Hyderabad", "Telangana", "500001"), ("Pune", "Maharashtra", "411001")]


def seed(db: Session) -> None:
    rnd = random.Random(42)
    init_platform(db)
    with unscoped(db):
        if db.scalars(select(Tenant).where(Tenant.slug == STORES[0]["slug"])).first():
            print("Demo data already present - nothing to do.")
            return
        pw = hash_password(PASSWORD)
        if not db.scalars(select(User).where(User.email == ADMIN_EMAIL.lower())).first():
            db.add(User(email=ADMIN_EMAIL.lower(), password_hash=hash_password(ADMIN_PASSWORD), full_name="Platform Admin", account_type="super_admin", email_verified=True))
        owner_role = db.scalars(select(Role).where(Role.name == "owner")).one()
        staff_role = db.scalars(select(Role).where(Role.name == "staff")).one()
        plans = {p.code: p for p in db.scalars(select(SubscriptionPlan)).all()}
        now = utcnow()

        for cfg in STORES:
            slug = cfg["slug"]
            tenant = Tenant(name=cfg["name"], slug=slug, status="active", email=f"hello@{slug}.test", currency="INR", approved_at=now - timedelta(days=100),
                            description=cfg["tagline"], tax_rate=Decimal(cfg["tax"]), shipping_flat_rate=Decimal(cfg["ship"]),
                            free_shipping_threshold=cfg["free"], created_at=now - timedelta(days=100),
                            storefront={"theme_color": cfg["color"], "layout": cfg["layout"], "hero_title": cfg["name"], "hero_subtitle": cfg["tagline"],
                                        "banner_url": f"https://picsum.photos/seed/{slug}-banner/1600/700",
                                        "announcement": "Free shipping on orders above ₹%s" % cfg["free"]},
                            payment_settings={"razorpay_enabled": True, "cod_enabled": True})
            db.add(tenant)
            db.flush()
            tid = tenant.id
            owner = User(email=f"owner@{slug}.test", password_hash=pw, full_name=f"{slug.title()} Owner", account_type="tenant_user", email_verified=True)
            staff = User(email=f"staff@{slug}.test", password_hash=pw, full_name=f"{slug.title()} Staff", account_type="tenant_user", email_verified=True)
            db.add_all([owner, staff])
            db.flush()
            db.add(TenantMember(tenant_id=tid, user_id=owner.id, role_id=owner_role.id, extra_permissions=[]))
            db.add(TenantMember(tenant_id=tid, user_id=staff.id, role_id=staff_role.id, extra_permissions=["products:write"], job_title="Fulfilment"))
            plan = plans[cfg["plan"]]
            sub = Subscription(tenant_id=tid, plan_id=plan.id, status="active", billing_cycle="monthly", current_period_start=now - timedelta(days=10),
                               current_period_end=now + timedelta(days=20))
            db.add(sub)
            db.flush()
            for m in range(3):
                paid_at = now - timedelta(days=30 * m + 5)
                if plan.price_monthly > 0:
                    db.add(SubscriptionPayment(tenant_id=tid, subscription_id=sub.id, amount=plan.price_monthly, status="paid", paid_at=paid_at,
                                               reference=f"INV-{slug[:3].upper()}-{m}", created_at=paid_at))

            # ---- catalogue
            products: list[Product] = []
            for ci, (cat_name, items) in enumerate(cfg["cats"].items()):
                cat = Category(tenant_id=tid, name=cat_name, slug=slugify(cat_name), sort_order=ci,
                               image_url=f"https://picsum.photos/seed/{slug}-cat-{slugify(cat_name)}/640/480")
                db.add(cat)
                db.flush()
                subs = []
                for si, sub_name in enumerate(SUBS.get(cat_name, [])):
                    sub = Category(tenant_id=tid, name=sub_name, slug=slugify(f"{cat_name}-{sub_name}"), parent_id=cat.id, sort_order=si,
                                   image_url=f"https://picsum.photos/seed/{slug}-sub-{slugify(sub_name)}/640/480")
                    db.add(sub)
                    subs.append(sub)
                db.flush()
                for pi_, (name, price, disc, sizes) in enumerate(items):
                    target = subs[pi_ % len(subs)] if subs else cat
                    sku = f"{slug[:3].upper()}-{slugify(name, 10).upper()}"
                    p = Product(tenant_id=tid, category_id=target.id, name=name, slug=slugify(name), sku=sku, price=Decimal(price), discount_percent=Decimal(disc),
                                description=f"{name} from {cfg['name']}. Quality you can feel, backed by our 14-day return policy.",
                                is_featured=rnd.random() < 0.3, status="active", created_at=now - timedelta(days=rnd.randint(20, 95)))
                    db.add(p)
                    db.flush()
                    for pos in range(2):
                        db.add(ProductImage(tenant_id=tid, product_id=p.id, url=f"https://picsum.photos/seed/{slug}-{slugify(name)}-{pos}/640/640",
                                            alt=name, position=pos, is_primary=pos == 0))
                    variant_names = sizes or ["Default"]
                    for vi, vname in enumerate(variant_names):
                        v = ProductVariant(tenant_id=tid, product_id=p.id, name=vname, sku=sku if vi == 0 else f"{sku}-{slugify(vname).upper()}",
                                           is_default=vi == 0, attributes={"option": vname} if sizes else {})
                        db.add(v)
                        db.flush()
                        db.add(Inventory(tenant_id=tid, product_id=p.id, variant_id=v.id, quantity_on_hand=rnd.randint(60, 150), quantity_reserved=0,
                                         low_stock_threshold=10))
                    products.append(p)
            db.flush()

            # ---- customers
            customers: list[Customer] = []
            for i in range(10):
                fn, ln = rnd.choice(FIRST), rnd.choice(LAST)
                email = f"customer{i + 1}@{slug}.test"
                user = User(email=email, password_hash=pw, full_name=f"{fn} {ln}", phone=f"98{rnd.randint(10000000, 99999999)}", account_type="customer",
                            email_verified=True)
                db.add(user)
                db.flush()
                c = Customer(tenant_id=tid, user_id=user.id, email=email, full_name=user.full_name, phone=user.phone,
                             created_at=now - timedelta(days=rnd.randint(5, 95)))
                db.add(c)
                db.flush()
                city, state, pin = rnd.choice(CITIES)
                db.add(Address(tenant_id=tid, customer_id=c.id, label="Home", full_name=c.full_name, phone=user.phone or "9800000000",
                               line1=f"{rnd.randint(1, 99)}, MG Road", city=city, state=state, postal_code=pin, country="IN", is_default=True))
                customers.append(c)
            db.flush()

            # ---- coupons
            db.add_all([
                Coupon(tenant_id=tid, code="WELCOME10", description="10% off your first order", discount_type="percentage", value=Decimal(10),
                       max_discount=Decimal(500), min_order_value=Decimal(0), per_customer_limit=1, expires_at=now + timedelta(days=90)),
                Coupon(tenant_id=tid, code="FLAT100", description="Flat ₹100 off orders above ₹999", discount_type="fixed", value=Decimal(100),
                       min_order_value=Decimal(999), usage_limit=500, expires_at=now + timedelta(days=60)),
            ])
            db.flush()
            welcome = db.scalars(select(Coupon).where(Coupon.tenant_id == tid, Coupon.code == "WELCOME10")).one()

            # ---- historical orders (spread over 90 days so analytics have shape)
            variants = {p.id: db.scalars(select(ProductVariant).where(ProductVariant.product_id == p.id)).all() for p in products}
            inventory = {i.variant_id: i for i in db.scalars(select(Inventory).where(Inventory.tenant_id == tid)).all()}
            delivered_pairs: list[tuple[Customer, Product, Order]] = []
            for n in range(45):
                cust = rnd.choice(customers)
                placed = now - timedelta(days=rnd.randint(0, 89), hours=rnd.randint(0, 23))
                status = rnd.choices(["DELIVERED", "SHIPPED", "PROCESSING", "CONFIRMED", "CANCELLED"], [58, 10, 10, 10, 12])[0]
                if (now - placed).days < 3 and status == "DELIVERED":
                    status = "SHIPPED"
                lines = [price_line(p, rnd.choice(variants[p.id]), rnd.randint(1, 3)) for p in rnd.sample(products, rnd.randint(1, 3))]
                use_coupon = rnd.random() < 0.15
                discount = q(sum((l.line_total for l in lines), Decimal(0)) * Decimal("0.10")) if use_coupon else Decimal(0)
                if use_coupon:
                    discount = min(discount, Decimal(500))
                totals = compute_totals(tenant, lines, discount, welcome if use_coupon else None)
                method = rnd.choice(["razorpay", "razorpay", "cod"])
                paid = status in ("DELIVERED", "SHIPPED", "PROCESSING", "CONFIRMED") and (method == "razorpay" or status == "DELIVERED")
                order = Order(tenant_id=tid, order_number=f"{slug[:3].upper()}-{placed:%y%m%d}-{secrets.token_hex(3).upper()}", customer_id=cust.id,
                              status=status, payment_status="paid" if paid else "unpaid", payment_method=method,
                              stock_state="released" if status == "CANCELLED" else "committed", currency="INR", subtotal=totals.subtotal,
                              discount_total=totals.discount, tax_total=totals.tax, shipping_total=totals.shipping, total=totals.total,
                              coupon_id=welcome.id if use_coupon else None, coupon_code="WELCOME10" if use_coupon else None,
                              shipping_address={"full_name": cust.full_name, "phone": cust.phone, "line1": "12, MG Road", "city": "Mumbai",
                                                "state": "Maharashtra", "postal_code": "400001", "country": "IN"},
                              placed_at=placed, created_at=placed, delivered_at=placed + timedelta(days=4) if status == "DELIVERED" else None,
                              assigned_to_id=staff.id if rnd.random() < 0.5 else None)
                db.add(order)
                db.flush()
                for l in lines:
                    db.add(OrderItem(tenant_id=tid, order_id=order.id, product_id=l.product.id, variant_id=l.variant.id, product_name=l.product.name,
                                     variant_name=None if l.variant.is_default else l.variant.name, sku=l.variant.sku, unit_price=l.unit_price,
                                     quantity=l.quantity, line_total=l.line_total))
                    if order.stock_state == "committed":
                        inv = inventory[l.variant.id]
                        inv.quantity_on_hand = max(inv.quantity_on_hand - l.quantity, 0)
                db.add(OrderStatusHistory(tenant_id=tid, order_id=order.id, from_status=None, to_status="PENDING", note="Order placed", created_at=placed))
                if status != "PENDING":
                    db.add(OrderStatusHistory(tenant_id=tid, order_id=order.id, from_status="PENDING", to_status=status, created_at=placed + timedelta(hours=2)))
                if status in ("SHIPPED", "DELIVERED"):
                    db.add(Shipment(tenant_id=tid, order_id=order.id, carrier="BlueDart", tracking_number=f"BD{rnd.randint(10**9, 10**10 - 1)}",
                                    status="delivered" if status == "DELIVERED" else "in_transit", shipped_at=placed + timedelta(days=1),
                                    delivered_at=order.delivered_at))
                if use_coupon:
                    db.add(CouponUsage(tenant_id=tid, coupon_id=welcome.id, customer_id=cust.id, order_id=order.id, discount_amount=totals.discount,
                                       released_at=now if status == "CANCELLED" else None))
                if status == "DELIVERED":
                    delivered_pairs.append((cust, lines[0].product, order))
            db.flush()

            # a few products are nearly out of stock so low-stock alerts are visible
            for p in rnd.sample(products, 2):
                inv = inventory[variants[p.id][0].id]
                inv.quantity_on_hand = rnd.randint(1, 6)
            for inv in inventory.values():
                db.add(StockMovement(tenant_id=tid, inventory_id=inv.id, product_id=inv.product_id, variant_id=inv.variant_id, movement_type="initial",
                                     quantity_change=inv.quantity_on_hand, reserved_change=0, on_hand_after=inv.quantity_on_hand, reserved_after=0,
                                     note="Seed stock", created_at=now - timedelta(days=95)))

            # ---- reviews (one per customer/product pair, only for delivered purchases)
            seen: set[tuple] = set()
            for cust, product, order in delivered_pairs[:14]:
                if (cust.id, product.id) in seen:
                    continue
                seen.add((cust.id, product.id))
                db.add(Review(tenant_id=tid, product_id=product.id, customer_id=cust.id, order_id=order.id, rating=rnd.choice([3, 4, 4, 5, 5]),
                              title=rnd.choice(["Great value", "Loved it", "As described", "Would buy again"]),
                              comment="Arrived on time and the quality is good."))
            db.flush()
            for p in products:
                rows = db.scalars(select(Review).where(Review.product_id == p.id)).all()
                if rows:
                    p.rating_count = len(rows)
                    p.rating_avg = q(Decimal(sum(r.rating for r in rows)) / len(rows))

        # a pending store waiting for super-admin approval
        pending_owner = User(email="owner@pending.test", password_hash=pw, full_name="Pending Owner", account_type="tenant_user", email_verified=True)
        db.add(pending_owner)
        db.flush()
        pending = Tenant(name="Bloom Florist", slug="bloom", status="pending", email="hello@bloom.test", currency="INR",
                         storefront={"theme_color": "#e11d48"}, payment_settings={"razorpay_enabled": True, "cod_enabled": True})
        db.add(pending)
        db.flush()
        db.add(TenantMember(tenant_id=pending.id, user_id=pending_owner.id, role_id=owner_role.id, extra_permissions=[]))
        db.add(Subscription(tenant_id=pending.id, plan_id=plans["starter"].id, status="trialing", trial_ends_at=now + timedelta(days=14),
                            current_period_start=now, current_period_end=now + timedelta(days=14)))
        db.commit()
    print("Seeded demo data. Admin: %s / %s   Owners: owner@<slug>.test / %s" % (ADMIN_EMAIL, ADMIN_PASSWORD, PASSWORD))


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed(session)
    finally:
        session.close()
