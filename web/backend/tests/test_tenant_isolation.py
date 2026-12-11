"""Cross-tenant security tests: Tenant A must never reach Tenant B's data, even with B's real resource ids."""
import uuid

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.errors import CrossTenantViolation
from app.core.tenant import bind_tenant, unscoped
from app.models import Product
from tests.helpers import API, buy, make_customer, make_product, make_store


@pytest.fixture
def two_stores(client):
    a, b = make_store(client, "alpha"), make_store(client, "beta")
    pa, pb = make_product(client, a, "Alpha Item", stock=5), make_product(client, b, "Beta Item", stock=5)
    return a, b, pa, pb


def test_cannot_read_other_tenants_product(client, two_stores):
    a, b, pa, pb = two_stores
    assert client.get(f"{API}/products/{pa['id']}", headers=a.headers).status_code == 200
    r = client.get(f"{API}/products/{pb['id']}", headers=a.headers)
    assert r.status_code == 404  # indistinguishable from a non-existent id


def test_cannot_modify_or_delete_other_tenants_product(client, two_stores):
    a, b, _, pb = two_stores
    assert client.patch(f"{API}/products/{pb['id']}", json={"name": "Hacked"}, headers=a.headers).status_code == 404
    assert client.delete(f"{API}/products/{pb['id']}", headers=a.headers).status_code == 404
    assert client.get(f"{API}/products/{pb['id']}", headers=b.headers).json()["name"] == "Beta Item"


def test_product_listing_only_contains_own_products(client, two_stores):
    a, _, pa, pb = two_stores
    ids = {p["id"] for p in client.get(f"{API}/products", headers=a.headers).json()["items"]}
    assert ids == {pa["id"]}


def test_tenant_id_in_body_or_query_is_ignored(client, two_stores):
    a, b, _, _ = two_stores
    r = client.post(f"{API}/products", json={"name": "Sneaky", "price": "10", "tenant_id": b.id}, headers=a.headers)
    assert r.status_code == 201
    mine = {p["name"] for p in client.get(f"{API}/products", headers=a.headers).json()["items"]}
    theirs = {p["name"] for p in client.get(f"{API}/products?tenant_id={b.id}", headers=a.headers).json()["items"]}
    assert "Sneaky" in mine and theirs == mine
    assert "Sneaky" not in {p["name"] for p in client.get(f"{API}/products", headers=b.headers).json()["items"]}


def test_owner_header_pointing_at_another_store_is_rejected(client, two_stores):
    a, b, _, pb = two_stores
    r = client.get(f"{API}/products/{pb['id']}", headers={**a.headers, **b.public})
    assert r.status_code == 403 and r.json()["error"]["code"] == "tenant_mismatch"


def test_cannot_access_other_tenants_orders(client, two_stores):
    a, b, pa, pb = two_stores
    cust_b = make_customer(client, b)
    order = buy(client, b, cust_b, pb)
    assert client.get(f"{API}/orders/{order['id']}", headers=b.headers).status_code == 200
    assert client.get(f"{API}/orders/{order['id']}", headers=a.headers).status_code == 404
    assert client.patch(f"{API}/orders/{order['id']}/status", json={"status": "PROCESSING"}, headers=a.headers).status_code == 404
    assert client.get(f"{API}/orders", headers=a.headers).json()["total"] == 0
    assert client.get(f"{API}/orders/{order['id']}/tracking", headers=a.headers).status_code == 404


def test_customer_cannot_see_another_customers_order(client, two_stores):
    _, b, _, pb = two_stores
    c1, c2 = make_customer(client, b, "c1@beta.com"), make_customer(client, b, "c2@beta.com")
    order = buy(client, b, c1, pb)
    assert client.get(f"{API}/orders/{order['id']}", headers=c2).status_code == 404
    assert client.post(f"{API}/orders/{order['id']}/cancel", json={}, headers=c2).status_code == 404


def test_cannot_access_other_tenants_customers(client, two_stores):
    a, b, _, _ = two_stores
    make_customer(client, b)
    cid = client.get(f"{API}/customers", headers=b.headers).json()["items"][0]["id"]
    assert client.get(f"{API}/customers/{cid}", headers=a.headers).status_code == 404
    assert client.patch(f"{API}/customers/{cid}", json={"status": "blocked"}, headers=a.headers).status_code == 404
    assert client.get(f"{API}/customers", headers=a.headers).json()["total"] == 0


def test_cannot_access_other_tenants_inventory(client, two_stores):
    a, b, _, pb = two_stores
    assert client.get(f"{API}/inventory/{pb['id']}", headers=a.headers).status_code == 404
    assert client.patch(f"{API}/inventory/{pb['id']}", json={"quantity_change": 100}, headers=a.headers).status_code == 404
    assert client.get(f"{API}/inventory/movements?product_id={pb['id']}", headers=a.headers).status_code == 404
    names = {i["product_name"] for i in client.get(f"{API}/inventory", headers=a.headers).json()["items"]}
    assert names == {"Alpha Item"}
    assert client.get(f"{API}/products/{pb['id']}", headers=b.headers).json()["available_stock"] == 5


def test_analytics_are_tenant_scoped(client, two_stores):
    a, b, _, pb = two_stores
    buy(client, b, make_customer(client, b), pb, qty=2)
    ob = client.get(f"{API}/analytics/overview", headers=b.headers).json()
    oa = client.get(f"{API}/analytics/overview", headers=a.headers).json()
    assert ob["total_orders"] == 1 and float(ob["total_revenue"]) == 200.0
    assert oa["total_orders"] == 0 and float(oa["total_revenue"]) == 0.0 and oa["total_customers"] == 0
    assert client.get(f"{API}/analytics/products", headers=a.headers).json()["best_sellers"] == []


def test_cannot_use_other_tenants_category_or_coupon_ids(client, two_stores):
    a, b, _, pb = two_stores
    cat = client.post(f"{API}/categories", json={"name": "Secret"}, headers=b.headers).json()
    r = client.post(f"{API}/products", json={"name": "X", "price": "5", "category_id": cat["id"]}, headers=a.headers)
    assert r.status_code == 404
    coupon = client.post(f"{API}/coupons", json={"code": "BONUS", "discount_type": "fixed", "value": "5"}, headers=b.headers).json()
    assert client.get(f"{API}/coupons/{coupon['id']}", headers=a.headers).status_code == 404
    assert client.delete(f"{API}/coupons/{coupon['id']}", headers=a.headers).status_code == 404
    r = client.post(f"{API}/coupons", json={"code": "MINE", "discount_type": "fixed", "value": "5", "product_ids": [pb["id"]]}, headers=a.headers)
    assert r.status_code == 400  # B's product id is not visible to A


def test_customer_cannot_use_foreign_address(client, two_stores):
    a, b, pa, _ = two_stores
    cb = make_customer(client, b)
    addr = client.post(f"{API}/customers/me/addresses", headers=cb, json={
        "full_name": "B", "phone": "9999999999", "line1": "x", "city": "c", "state": "s", "postal_code": "12345"}).json()
    ca = make_customer(client, a)
    client.post(f"{API}/cart/items", json={"product_id": pa["id"], "quantity": 1}, headers=ca)
    r = client.post(f"{API}/orders", json={"address_id": addr["id"], "payment_method": "cod"}, headers=ca)
    assert r.status_code == 404


def test_public_storefront_is_isolated_by_slug(client, two_stores):
    a, b, pa, pb = two_stores
    assert client.get(f"{API}/products", headers=a.public).json()["items"][0]["id"] == pa["id"]
    assert client.get(f"{API}/products/{pb['id']}", headers=a.public).status_code == 404
    assert client.get(f"{API}/products").status_code == 400  # no store specified
    assert client.get(f"{API}/products", headers={"X-Tenant-Slug": "nope"}).status_code == 404


def test_suspended_or_pending_store_is_not_public(client, admin_headers):
    a = make_store(client, "alpha")
    make_product(client, a)
    client.patch(f"{API}/admin/tenants/{a.id}/status", json={"status": "suspended", "reason": "abuse"}, headers=admin_headers)
    assert client.get(f"{API}/products", headers=a.public).status_code == 403
    assert client.get(f"{API}/products", headers=a.headers).status_code == 403  # owner locked out too
    client.patch(f"{API}/admin/tenants/{a.id}/status", json={"status": "active"}, headers=admin_headers)
    assert client.get(f"{API}/products", headers=a.public).status_code == 200


def test_tenant_admin_routes_forbidden_for_non_admins(client, two_stores):
    a, *_ = two_stores
    assert client.get(f"{API}/admin/tenants", headers=a.headers).status_code == 403
    assert client.get(f"{API}/admin/analytics", headers=a.headers).status_code == 403
    assert client.get(f"{API}/admin/tenants").status_code == 401


def test_super_admin_has_cross_tenant_view(client, admin_headers, two_stores):
    r = client.get(f"{API}/admin/tenants", headers=admin_headers)
    assert r.status_code == 200 and r.json()["total"] == 2
    assert client.get(f"{API}/admin/analytics", headers=admin_headers).status_code == 200


# ------------------------------------------------------------------ ORM-level guarantees (independent of the API layer)
def test_session_without_tenant_sees_nothing_and_bound_session_is_scoped(client, two_stores):
    a, b, pa, pb = two_stores
    db = SessionLocal()
    try:
        assert db.scalars(select(Product)).all() == []  # fail closed
        bind_tenant(db, uuid.UUID(a.id))
        assert {p.name for p in db.scalars(select(Product)).all()} == {"Alpha Item"}
        assert db.get(Product, uuid.UUID(pb["id"])) is None
        with unscoped(db):
            assert len(db.scalars(select(Product)).all()) == 2
    finally:
        db.close()


def test_orm_blocks_cross_tenant_writes(client, two_stores):
    a, b, pa, pb = two_stores
    db = SessionLocal()
    try:
        bind_tenant(db, uuid.UUID(a.id))
        db.add(Product(tenant_id=uuid.UUID(b.id), name="Evil", slug="evil", sku="EVIL", price=1))
        with pytest.raises(CrossTenantViolation):
            db.flush()
        db.rollback()
        mine = db.scalars(select(Product)).first()
        mine.tenant_id = uuid.UUID(b.id)  # attempt to move a row to another tenant
        with pytest.raises(CrossTenantViolation):
            db.flush()
    finally:
        db.rollback()
        db.close()


def test_background_job_preserves_tenant_context(client, two_stores):
    from app.tasks.context import run_in_tenant

    a, b, *_ = two_stores
    seen = {}

    def job(db, tenant_id):
        seen["names"] = {p.name for p in db.scalars(select(Product)).all()}

    run_in_tenant(uuid.UUID(b.id), job)
    assert seen["names"] == {"Beta Item"}
