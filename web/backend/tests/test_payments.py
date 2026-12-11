import hashlib
import hmac
import json

from app.services.payment_gateway import MOCK_SECRET
from tests.helpers import API, add_to_cart, make_address, make_customer, make_product, make_store


def online_order(client, store, cust, product, qty=1):
    add_to_cart(client, cust, product, qty)
    addr = make_address(client, cust)
    r = client.post(f"{API}/orders", json={"address_id": addr["id"], "payment_method": "razorpay"}, headers=cust)
    assert r.status_code == 201, r.text
    return r.json()


def sign(order_id, payment_id, secret=MOCK_SECRET):
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def stock(client, store, product):
    return client.get(f"{API}/products/{product['id']}", headers=store.headers).json()["available_stock"]


def test_online_order_reserves_stock_and_stays_pending(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p, 2)
    assert o["status"] == "PENDING" and o["payment_status"] == "unpaid" and o["expires_at"]
    assert stock(client, s, p) == 3  # reserved immediately
    # the owner cannot confirm an unpaid online order by hand
    r = client.patch(f"{API}/orders/{o['id']}/status", json={"status": "CONFIRMED"}, headers=s.headers)
    assert r.status_code == 400 and r.json()["error"]["code"] == "order_unpaid"


def test_payment_success_flow_with_signature_verification(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p)
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()
    assert po["amount"] == 100000 and po["mock"] is True
    assert client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()["provider_order_id"] == po["provider_order_id"]
    paid = client.post(f"{API}/payments/mock/pay", json={"provider_order_id": po["provider_order_id"]}, headers=c).json()
    verify = {k: paid[k] for k in ("razorpay_order_id", "razorpay_payment_id", "razorpay_signature")}

    forged = client.post(f"{API}/payments/verify", json={**verify, "razorpay_signature": "0" * 64}, headers=c)
    assert forged.status_code == 400 and forged.json()["error"]["code"] == "invalid_signature"
    assert client.get(f"{API}/orders/{o['id']}", headers=c).json()["payment_status"] == "unpaid"

    ok = client.post(f"{API}/payments/verify", json=verify, headers=c)
    assert ok.status_code == 200 and ok.json()["status"] == "CONFIRMED" and ok.json()["payment_status"] == "paid"
    again = client.post(f"{API}/payments/verify", json=verify, headers=c)  # idempotent replay
    assert again.status_code == 200 and again.json()["status"] == "CONFIRMED"
    assert stock(client, s, p) == 4
    hist = client.get(f"{API}/payments", headers=s.headers).json()
    assert hist["total"] == 1 and hist["items"][0]["status"] == "captured"


def test_failed_payment_is_not_marked_paid(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p)
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()
    paid = client.post(f"{API}/payments/mock/pay", json={"provider_order_id": po["provider_order_id"], "fail": True}, headers=c).json()
    r = client.post(f"{API}/payments/verify", json={k: paid[k] for k in ("razorpay_order_id", "razorpay_payment_id", "razorpay_signature")}, headers=c)
    assert r.status_code == 400 and r.json()["error"]["code"] == "payment_failed"
    got = client.get(f"{API}/orders/{o['id']}", headers=c).json()
    assert got["status"] == "PENDING" and got["payment_status"] == "failed"


def test_other_customer_cannot_verify_or_pay_my_order(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c1, c2 = make_customer(client, s, "c1@a.com"), make_customer(client, s, "c2@a.com")
    o = online_order(client, s, c1, p)
    assert client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c2).status_code == 404
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c1).json()
    paid = client.post(f"{API}/payments/mock/pay", json={"provider_order_id": po["provider_order_id"]}, headers=c1).json()
    r = client.post(f"{API}/payments/verify", json={k: paid[k] for k in ("razorpay_order_id", "razorpay_payment_id", "razorpay_signature")}, headers=c2)
    assert r.status_code == 404


def webhook(client, slug, payload, secret=MOCK_SECRET, event_id="evt_1"):
    body = json.dumps(payload).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post(f"{API}/payments/webhook/{slug}", content=body, headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": event_id, "Content-Type": "application/json"})


def test_webhook_confirms_payment_idempotently_and_rejects_bad_signature(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p)
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_web_1", "order_id": po["provider_order_id"], "amount": 100000}}}}
    assert webhook(client, "alpha", payload, secret="wrong").status_code == 401
    assert client.get(f"{API}/orders/{o['id']}", headers=c).json()["status"] == "PENDING"
    assert webhook(client, "alpha", payload).json() == {"status": "processed"}
    assert webhook(client, "alpha", payload).json() == {"status": "duplicate"}
    got = client.get(f"{API}/orders/{o['id']}", headers=c).json()
    assert got["status"] == "CONFIRMED" and got["payment_status"] == "paid"
    assert stock(client, s, p) == 4  # stock deducted exactly once


def test_webhook_amount_mismatch_does_not_confirm(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p)
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_x", "order_id": po["provider_order_id"], "amount": 100}}}}
    webhook(client, "alpha", payload)
    assert client.get(f"{API}/orders/{o['id']}", headers=c).json()["payment_status"] == "unpaid"


def test_webhook_for_other_tenant_order_is_ignored(client):
    a, b = make_store(client, "alpha"), make_store(client, "beta")
    p = make_product(client, a, "Phone", "1000.00", 5)
    c = make_customer(client, a)
    o = online_order(client, a, c, p)
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_z", "order_id": po["provider_order_id"], "amount": 100000}}}}
    webhook(client, "beta", payload)  # delivered to the wrong tenant's endpoint
    assert client.get(f"{API}/orders/{o['id']}", headers=c).json()["payment_status"] == "unpaid"


def test_refund_flow(client):
    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p)
    po = client.post(f"{API}/payments/create-order", json={"order_id": o["id"]}, headers=c).json()
    paid = client.post(f"{API}/payments/mock/pay", json={"provider_order_id": po["provider_order_id"]}, headers=c).json()
    client.post(f"{API}/payments/verify", json={k: paid[k] for k in ("razorpay_order_id", "razorpay_payment_id", "razorpay_signature")}, headers=c)
    r = client.post(f"{API}/payments/orders/{o['id']}/refund", json={"amount": "100.00"}, headers=s.headers)
    assert r.status_code == 200 and r.json()["status"] == "partially_refunded"
    assert client.post(f"{API}/payments/orders/{o['id']}/refund", json={}, headers=s.headers).json()["error"]["code"] == "refund_requires_cancel"
    assert client.post(f"{API}/payments/orders/{o['id']}/refund", json={"amount": "5000"}, headers=s.headers).status_code == 400
    client.patch(f"{API}/orders/{o['id']}/status", json={"status": "CANCELLED"}, headers=s.headers)
    assert stock(client, s, p) == 5
    r = client.post(f"{API}/payments/orders/{o['id']}/refund", json={}, headers=s.headers)
    assert r.status_code == 200 and r.json()["status"] == "refunded" and r.json()["refunded_amount"] == "1000.00"
    final = client.get(f"{API}/orders/{o['id']}", headers=s.headers).json()
    assert final["status"] == "REFUNDED" and final["payment_status"] == "refunded"
    assert client.post(f"{API}/payments/orders/{o['id']}/refund", json={}, headers=c).status_code == 403  # customers cannot refund


def test_expired_pending_orders_release_stock(client):
    from datetime import timedelta
    from sqlalchemy import update
    import uuid
    from app.core.database import SessionLocal, utcnow
    from app.models import Order
    from app.core.tenant import bind_tenant
    from app.tasks.context import run_in_tenant
    from app.tasks.notifications import expire_pending_orders

    s = make_store(client, "alpha")
    p = make_product(client, s, "Phone", "1000.00", 5)
    c = make_customer(client, s)
    o = online_order(client, s, c, p, 3)
    assert stock(client, s, p) == 2
    db = SessionLocal()
    bind_tenant(db, uuid.UUID(s.id))
    db.execute(update(Order).where(Order.tenant_id == uuid.UUID(s.id)).values(expires_at=utcnow() - timedelta(minutes=1)))
    db.commit()
    db.close()
    assert run_in_tenant(uuid.UUID(s.id), expire_pending_orders) == 1
    assert client.get(f"{API}/orders/{o['id']}", headers=c).json()["status"] == "CANCELLED"
    assert stock(client, s, p) == 5
