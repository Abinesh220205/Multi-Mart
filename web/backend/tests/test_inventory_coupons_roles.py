from datetime import datetime, timedelta, timezone

from tests.helpers import API, PASSWORD, add_to_cart, buy, make_address, make_customer, make_product, make_store


# ---------------------------------------------------------------- inventory
def test_inventory_adjustments_history_and_low_stock(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Bolt", "5.00", 20)
    url = f"{API}/inventory/{p['id']}"
    assert client.patch(url, json={"quantity_change": -15, "reason": "damaged"}, headers=s.headers).json()[0]["quantity_on_hand"] == 5
    assert client.patch(url, json={"set_quantity": 50}, headers=s.headers).json()[0]["available"] == 50
    assert client.patch(url, json={"quantity_change": -500}, headers=s.headers).status_code == 409
    assert client.patch(url, json={"quantity_change": 1, "set_quantity": 2}, headers=s.headers).status_code == 400
    assert client.patch(url, json={"low_stock_threshold": 60}, headers=s.headers).json()[0]["is_low"] is True
    assert client.get(f"{API}/inventory?low_stock=true", headers=s.headers).json()["total"] == 1
    assert client.get(f"{API}/analytics/overview", headers=s.headers).json()["low_stock_products"][0]["name"] == "Bolt"
    moves = client.get(f"{API}/inventory/movements?product_id={p['id']}", headers=s.headers).json()["items"]
    assert sorted(m["quantity_change"] for m in moves) == [-15, 20, 45]


def test_cannot_reduce_stock_below_reserved(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Bolt", "5.00", 10)
    c = make_customer(client, s)
    add_to_cart(client, c, p, 4)
    addr = make_address(client, c)
    client.post(f"{API}/orders", json={"address_id": addr["id"], "payment_method": "razorpay"}, headers=c)  # reserves 4
    r = client.patch(f"{API}/inventory/{p['id']}", json={"set_quantity": 2}, headers=s.headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "below_reserved"


# ---------------------------------------------------------------- coupons
def apply(client, c, code):
    return client.post(f"{API}/cart/coupon", json={"code": code}, headers=c)


def test_coupon_rules(client):
    s = make_store(client, "alpha")
    p1, p2 = make_product(client, s, "One", "100.00", 50), make_product(client, s, "Two", "300.00", 50)
    c1, c2 = make_customer(client, s, "c1@a.com"), make_customer(client, s, "c2@a.com")
    cust_id = client.get(f"{API}/customers/me", headers=c1).json()["id"]
    mk = lambda **kw: client.post(f"{API}/coupons", json=kw, headers=s.headers)  # noqa: E731
    past, future = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(), (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    mk(code="PCT", discount_type="percentage", value="50", max_discount="30")
    mk(code="FIXED", discount_type="fixed", value="1000")
    mk(code="MIN", discount_type="fixed", value="10", min_order_value="500")
    mk(code="OLD", discount_type="fixed", value="10", expires_at=past)
    mk(code="SOON", discount_type="fixed", value="10", starts_at=future)
    mk(code="ONLYP2", discount_type="percentage", value="10", product_ids=[p2["id"]])
    mk(code="VIP", discount_type="fixed", value="10", customer_id=cust_id)
    mk(code="ONCE", discount_type="fixed", value="10", usage_limit=1)
    add_to_cart(client, c1, p1)
    assert client.post(f"{API}/coupons", json={"code": "PCT", "discount_type": "fixed", "value": "1"}, headers=s.headers).status_code == 409
    assert apply(client, c1, "PCT").json()["discount"] == "30.00"  # 50% of 100 = 50, capped at 30
    assert apply(client, c1, "FIXED").json()["discount"] == "100.00"  # never exceeds the cart value
    for code, fragment in [("MIN", "Minimum"), ("OLD", "expired"), ("SOON", "not active"), ("ONLYP2", "does not apply"), ("NOPE", "not valid")]:
        r = apply(client, c1, code)
        assert r.status_code == 422 and fragment in r.json()["error"]["message"], (code, r.text)
    assert apply(client, c1, "VIP").status_code == 200
    add_to_cart(client, c2, p1)
    assert apply(client, c2, "VIP").status_code == 422  # customer-specific
    add_to_cart(client, c1, p2)
    assert apply(client, c1, "ONLYP2").json()["discount"] == "30.00"  # only the 300 line is eligible
    # usage limit: first order consumes it, the next customer is refused, cancelling releases it
    assert apply(client, c1, "ONCE").status_code == 200
    addr = make_address(client, c1)
    order = client.post(f"{API}/orders", json={"address_id": addr["id"], "payment_method": "cod"}, headers=c1).json()
    assert order["coupon_code"] == "ONCE"
    assert apply(client, c2, "ONCE").status_code == 422
    client.post(f"{API}/orders/{order['id']}/cancel", json={}, headers=c1)
    assert apply(client, c2, "ONCE").status_code == 200


def test_coupon_validation_errors(client):
    s = make_store(client, "alpha")
    body = {"code": "X1", "discount_type": "percentage", "value": "10"}
    assert client.post(f"{API}/coupons", json=body, headers=s.headers).status_code == 422  # code too short
    assert client.post(f"{API}/coupons", json={**body, "code": "BAD1", "value": "150"}, headers=s.headers).status_code == 400
    assert client.post(f"{API}/coupons", json={**body, "code": "BAD2", "value": "0"}, headers=s.headers).status_code == 422


# ---------------------------------------------------------------- roles & permissions
def make_staff(client, store, email="staff@alpha.com", extra=None):
    r = client.post(f"{API}/tenants/me/employees", headers=store.headers,
                    json={"email": email, "full_name": "Sam Staff", "password": PASSWORD, "extra_permissions": extra or []})
    assert r.status_code == 201, r.text
    login = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD}).json()
    return {"Authorization": f"Bearer {login['access_token']}"}, r.json()


def test_staff_permissions(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Thing", "10.00", 10)
    staff, member = make_staff(client, s)
    assert client.get(f"{API}/products", headers=staff).status_code == 200
    assert client.post(f"{API}/products", json={"name": "N", "price": "1"}, headers=staff).status_code == 403
    assert client.get(f"{API}/analytics/overview", headers=staff).status_code == 403
    assert client.get(f"{API}/coupons", headers=staff).status_code == 403
    assert client.get(f"{API}/tenants/me/employees", headers=staff).status_code == 403
    assert client.patch(f"{API}/tenants/me", json={"name": "Hacked"}, headers=staff).status_code == 403
    assert client.patch(f"{API}/inventory/{p['id']}", json={"quantity_change": 5}, headers=staff).status_code == 200
    assert client.get(f"{API}/customers", headers=staff).status_code == 200
    # granting an extra permission lets the owner delegate product management
    client.patch(f"{API}/tenants/me/employees/{member['id']}", json={"extra_permissions": ["products:write"]}, headers=s.headers)
    assert client.post(f"{API}/products", json={"name": "N", "price": "1"}, headers=staff).status_code == 201
    assert client.patch(f"{API}/tenants/me/employees/{member['id']}", json={"extra_permissions": ["employees:manage"]}, headers=s.headers).status_code == 400


def test_staff_sees_only_assigned_orders(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Thing", "10.00", 10)
    staff, member = make_staff(client, s)
    c = make_customer(client, s)
    o1, o2 = buy(client, s, c, p), buy(client, s, c, p)
    assert client.get(f"{API}/orders", headers=staff).json()["total"] == 0
    assert client.get(f"{API}/orders/{o1['id']}", headers=staff).status_code == 404
    r = client.patch(f"{API}/orders/{o1['id']}/assign", json={"user_id": member["user_id"]}, headers=s.headers)
    assert r.status_code == 200
    assert [o["id"] for o in client.get(f"{API}/orders", headers=staff).json()["items"]] == [o1["id"]]
    assert client.patch(f"{API}/orders/{o1['id']}/status", json={"status": "PROCESSING"}, headers=staff).status_code == 200
    assert client.patch(f"{API}/orders/{o2['id']}/status", json={"status": "PROCESSING"}, headers=staff).status_code == 404
    assert client.patch(f"{API}/orders/{o1['id']}/assign", json={"user_id": member["user_id"]}, headers=staff).status_code == 403


def test_customer_cannot_use_staff_endpoints(client):
    s = make_store(client, "alpha")
    c = make_customer(client, s)
    for path in ("/customers", "/inventory", "/coupons", "/analytics/overview", "/tenants/me/employees"):
        assert client.get(f"{API}{path}", headers=c).status_code == 403, path
    assert client.post(f"{API}/products", json={"name": "N", "price": "1"}, headers=c).status_code == 403


def test_plan_limits_enforced(client, admin_headers):
    s = make_store(client, "alpha")
    plans = client.get(f"{API}/admin/plans", headers=admin_headers).json()
    starter = next(p for p in plans if p["code"] == "starter")
    client.patch(f"{API}/admin/plans/{starter['id']}", json={"max_products": 2, "max_staff": 1}, headers=admin_headers)
    make_product(client, s, "A"), make_product(client, s, "B")
    r = client.post(f"{API}/products", json={"name": "C", "price": "1"}, headers=s.headers)
    assert r.status_code == 402 and r.json()["error"]["code"] == "plan_limit_exceeded"
    make_staff(client, s, "one@alpha.com")
    r = client.post(f"{API}/tenants/me/employees", json={"email": "two@alpha.com", "full_name": "T", "password": PASSWORD}, headers=s.headers)
    assert r.status_code == 402


# ---------------------------------------------------------------- platform admin
def test_admin_tenant_lifecycle_and_analytics(client, admin_headers, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.AUTO_APPROVE_TENANTS", False)
    s = make_store(client, "pendingshop")
    assert s.tenant["status"] == "pending"
    assert client.get(f"{API}/products", headers=s.public).status_code == 404  # invisible until approved
    assert client.get(f"{API}/products", headers=s.headers).status_code == 200  # owner can still set up
    r = client.patch(f"{API}/admin/tenants/{s.id}/status", json={"status": "active"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["status"] == "active"
    assert client.get(f"{API}/products", headers=s.public).status_code == 200
    listing = client.get(f"{API}/admin/tenants?status=active&q=pending", headers=admin_headers).json()
    assert listing["total"] == 1 and listing["items"][0]["plan_code"] == "starter"
    stats = client.get(f"{API}/admin/analytics", headers=admin_headers).json()
    assert stats["total_tenants"] == 1 and stats["tenants_by_status"] == {"active": 1}


def test_subscription_payment_flow(client, admin_headers):
    s = make_store(client, "alpha")
    sub = client.post(f"{API}/subscriptions/me", json={"plan_code": "growth", "billing_cycle": "monthly"}, headers=s.headers).json()
    assert sub["status"] == "past_due" and sub["plan"]["code"] == "growth"
    pays = client.get(f"{API}/subscriptions/me/payments", headers=s.headers).json()
    assert pays[0]["status"] == "pending" and pays[0]["amount"] == "999.00"
    r = client.patch(f"{API}/admin/subscription-payments/{pays[0]['id']}", json={"status": "paid"}, headers=admin_headers)
    assert r.status_code == 200
    assert client.get(f"{API}/subscriptions/me", headers=s.headers).json()["status"] == "active"
    assert float(client.get(f"{API}/admin/analytics", headers=admin_headers).json()["platform_revenue"]) == 999.0
    assert client.get(f"{API}/admin/subscription-payments", headers=admin_headers).json()["total"] == 1


def test_audit_log_records_changes(client):
    s = make_store(client, "alpha")
    make_product(client, s, "Logged")
    logs = client.get(f"{API}/tenants/me/audit-logs", headers=s.headers).json()
    actions = {entry["action"] for entry in logs["items"]}
    assert {"tenant.created", "product.created"} <= actions
