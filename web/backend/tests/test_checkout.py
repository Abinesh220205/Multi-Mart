from decimal import Decimal

from tests.helpers import API, add_to_cart, buy, make_address, make_customer, make_product, make_store, place_order


def test_cart_operations_and_stock_limits(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Mug", "50.00", 3)
    c = make_customer(client, s)
    assert client.get(f"{API}/cart").status_code == 401
    cart = add_to_cart(client, c, p, 2).json()
    assert cart["item_count"] == 2 and cart["subtotal"] == "100.00"
    r = add_to_cart(client, c, p, 2)  # would exceed stock (2 + 2 > 3)
    assert r.status_code == 409 and r.json()["error"]["code"] == "insufficient_stock"
    item = cart["items"][0]
    assert client.patch(f"{API}/cart/items/{item['id']}", json={"quantity": 3}, headers=c).json()["total"] == "150.00"
    assert client.patch(f"{API}/cart/items/{item['id']}", json={"quantity": 4}, headers=c).status_code == 409
    assert client.patch(f"{API}/cart/items/{item['id']}", json={"quantity": 0}, headers=c).status_code == 422
    assert client.delete(f"{API}/cart/items/{item['id']}", headers=c).json()["items"] == []


def test_server_side_totals_with_coupon_tax_shipping(client):
    s = make_store(client, "alpha")
    client.patch(f"{API}/tenants/me", json={"tax_rate": "10", "shipping_flat_rate": "50"}, headers=s.headers)
    p = make_product(client, s, "Lamp", "200.00", 10)
    client.post(f"{API}/coupons", json={"code": "save10", "discount_type": "percentage", "value": "10"}, headers=s.headers)
    c = make_customer(client, s)
    add_to_cart(client, c, p, 2)
    cart = client.post(f"{API}/cart/coupon", json={"code": "SAVE10"}, headers=c).json()
    # 400 subtotal - 40 discount = 360; tax 36; shipping 50 => 446
    assert (cart["subtotal"], cart["discount"], cart["tax"], cart["shipping"], cart["total"]) == ("400.00", "40.00", "36.00", "50.00", "446.00")
    order = place_order(client, c).json()
    assert order["total"] == "446.00" and order["coupon_code"] == "SAVE10" and order["status"] == "CONFIRMED"
    assert client.get(f"{API}/cart", headers=c).json()["items"] == []


def test_client_cannot_inject_prices(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Gem", "999.00", 5)
    c = make_customer(client, s)
    r = client.post(f"{API}/cart/items", json={"product_id": p["id"], "quantity": 1, "price": "1.00", "unit_price": "1.00"}, headers=c)
    assert r.json()["total"] == "999.00"
    addr = make_address(client, c)
    o = client.post(f"{API}/orders", json={"address_id": addr["id"], "payment_method": "cod", "total": "1.00", "subtotal": "1.00"}, headers=c).json()
    assert o["total"] == "999.00"


def test_order_deducts_inventory_and_cancel_restores(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Pen", "10.00", 10)
    c = make_customer(client, s)
    order = buy(client, s, c, p, qty=4)
    assert client.get(f"{API}/products/{p['id']}", headers=s.headers).json()["available_stock"] == 6
    r = client.post(f"{API}/orders/{order['id']}/cancel", json={"reason": "changed mind"}, headers=c)
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
    assert client.get(f"{API}/products/{p['id']}", headers=s.headers).json()["available_stock"] == 10
    kinds = [m["movement_type"] for m in client.get(f"{API}/inventory/movements?product_id={p['id']}", headers=s.headers).json()["items"]]
    assert {"initial", "reservation", "sale", "cancellation_restock"} <= set(kinds)


def test_cannot_oversell(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Last One", "10.00", 1)
    c1, c2 = make_customer(client, s, "c1@a.com"), make_customer(client, s, "c2@a.com")
    assert add_to_cart(client, c1, p).status_code == 201 and add_to_cart(client, c2, p).status_code == 201
    assert place_order(client, c1).status_code == 201
    r = place_order(client, c2)
    assert r.status_code == 409 and r.json()["error"]["code"] == "cart_has_issues"
    assert client.get(f"{API}/products/{p['id']}", headers=s.headers).json()["available_stock"] == 0


def test_empty_cart_and_unavailable_product(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Soon Gone", "10.00", 5)
    c = make_customer(client, s)
    assert place_order(client, c).json()["error"]["code"] == "cart_empty"
    add_to_cart(client, c, p)
    client.patch(f"{API}/products/{p['id']}", json={"status": "archived"}, headers=s.headers)
    assert place_order(client, c).status_code == 409
    assert add_to_cart(client, c, p).status_code == 404


def test_idempotent_order_creation(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Idem", "10.00", 5)
    c = make_customer(client, s)
    add_to_cart(client, c, p)
    addr = make_address(client, c)
    h = {**c, "Idempotency-Key": "abc-123"}
    body = {"address_id": addr["id"], "payment_method": "cod"}
    r1, r2 = client.post(f"{API}/orders", json=body, headers=h), client.post(f"{API}/orders", json=body, headers=h)
    assert r1.status_code == r2.status_code == 201 and r1.json()["id"] == r2.json()["id"]
    assert client.get(f"{API}/orders", headers=c).json()["total"] == 1


def test_order_status_machine(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Flow", "10.00", 5)
    c = make_customer(client, s)
    o = buy(client, s, c, p)
    up = lambda st, **kw: client.patch(f"{API}/orders/{o['id']}/status", json={"status": st, **kw}, headers=s.headers)  # noqa: E731
    assert up("DELIVERED").status_code == 400 and up("DELIVERED").json()["error"]["code"] == "invalid_transition"
    assert up("PROCESSING").status_code == 200
    r = up("SHIPPED", carrier="BlueDart", tracking_number="TRK1")
    assert r.json()["shipment"]["tracking_number"] == "TRK1"
    assert up("REFUNDED").status_code == 400
    assert up("DELIVERED").json()["payment_status"] == "paid"  # COD collected on delivery
    assert client.post(f"{API}/orders/{o['id']}/cancel", json={}, headers=c).status_code == 400
    assert client.post(f"{API}/orders/{o['id']}/return", json={"reason": "wrong size"}, headers=c).json()["status"] == "RETURN_REQUESTED"
    assert up("RETURNED").status_code == 200
    assert client.get(f"{API}/products/{p['id']}", headers=s.headers).json()["available_stock"] == 5  # restocked
    tracking = client.get(f"{API}/orders/{o['id']}/tracking", headers=c).json()
    assert [h["to_status"] for h in tracking["history"]][-1] == "RETURNED"
    order_no = o["order_number"]
    assert client.get(f"{API}/orders?q={order_no}", headers=s.headers).json()["total"] == 1


def test_review_requires_delivered_purchase(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Rev", "10.00", 5)
    c = make_customer(client, s)
    r = client.post(f"{API}/products/{p['id']}/reviews", json={"rating": 5}, headers=c)
    assert r.status_code == 403
    o = buy(client, s, c, p)
    for st in ("PROCESSING", "SHIPPED", "DELIVERED"):
        client.patch(f"{API}/orders/{o['id']}/status", json={"status": st}, headers=s.headers)
    assert client.post(f"{API}/products/{p['id']}/reviews", json={"rating": 4, "comment": "good"}, headers=c).status_code == 201
    assert client.post(f"{API}/products/{p['id']}/reviews", json={"rating": 5}, headers=c).status_code == 409
    assert client.post(f"{API}/products/{p['id']}/reviews", json={"rating": 9}, headers=c).status_code == 422
    prod = client.get(f"{API}/products/{p['id']}", headers=s.public).json()
    assert prod["rating_count"] == 1 and Decimal(prod["rating_avg"]) == Decimal("4.00")


def test_wishlist_and_addresses(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Wish", "10.00", 5)
    c = make_customer(client, s)
    assert client.post(f"{API}/wishlist/{p['id']}", headers=c).status_code == 201
    client.post(f"{API}/wishlist/{p['id']}", headers=c)  # idempotent
    assert [x["id"] for x in client.get(f"{API}/wishlist", headers=c).json()] == [p["id"]]
    client.delete(f"{API}/wishlist/{p['id']}", headers=c)
    assert client.get(f"{API}/wishlist", headers=c).json() == []
    a1, a2 = make_address(client, c), make_address(client, c)
    addrs = client.get(f"{API}/customers/me/addresses", headers=c).json()
    assert sum(a["is_default"] for a in addrs) == 1 and a1["is_default"]
    client.patch(f"{API}/customers/me/addresses/{a2['id']}", json={"is_default": True}, headers=c)
    assert [a["id"] for a in client.get(f"{API}/customers/me/addresses", headers=c).json() if a["is_default"]] == [a2["id"]]
