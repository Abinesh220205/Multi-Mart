"""Payment gateway abstraction: Razorpay (test/live keys) and an in-process mock for local development/tests.

Card numbers / CVV never touch this backend - Razorpay Checkout collects them; we only keep gateway references.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import AppError, ServiceUnavailable
from app.core.security import decrypt_secret

MOCK_SECRET = "mock_gateway_secret"
RAZORPAY_API = "https://api.razorpay.com/v1"


class GatewayError(AppError):
    status_code = 502
    code = "gateway_error"
    default_message = "The payment provider returned an error"


def _hmac(secret: str, payload: bytes) -> str:
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


class PaymentGateway:
    provider = "razorpay"
    mock = False

    def __init__(self, key_id: str, key_secret: str, webhook_secret: str = ""):
        self.key_id, self.key_secret, self.webhook_secret = key_id, key_secret, webhook_secret

    def verify_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        expected = _hmac(self.key_secret, f"{order_id}|{payment_id}".encode())
        return hmac.compare_digest(expected, signature or "")

    def verify_webhook(self, body: bytes, signature: str) -> bool:
        if not self.webhook_secret:
            return False
        return hmac.compare_digest(_hmac(self.webhook_secret, body), signature or "")

    # to be implemented by subclasses
    def create_order(self, amount: int, currency: str, receipt: str, notes: dict[str, str]) -> dict[str, Any]: ...
    def fetch_payment(self, payment_id: str) -> dict[str, Any]: ...
    def capture(self, payment_id: str, amount: int, currency: str) -> dict[str, Any]: ...
    def refund(self, payment_id: str, amount: int, notes: dict[str, str]) -> dict[str, Any]: ...


class RazorpayGateway(PaymentGateway):
    def _request(self, method: str, path: str, json: dict | None = None) -> dict[str, Any]:
        try:
            resp = httpx.request(method, f"{RAZORPAY_API}{path}", json=json, auth=(self.key_id, self.key_secret), timeout=15)
        except httpx.HTTPError as exc:
            raise GatewayError("Could not reach the payment provider") from exc
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("error", {}).get("description", "")
            except ValueError:
                detail = ""
            raise GatewayError(f"Payment provider error: {detail}"[:200] if detail else None)
        return resp.json()

    def create_order(self, amount, currency, receipt, notes):
        return self._request("POST", "/orders", {"amount": amount, "currency": currency, "receipt": receipt[:40], "notes": notes})

    def fetch_payment(self, payment_id):
        return self._request("GET", f"/payments/{payment_id}")

    def capture(self, payment_id, amount, currency):
        return self._request("POST", f"/payments/{payment_id}/capture", {"amount": amount, "currency": currency})

    def refund(self, payment_id, amount, notes):
        return self._request("POST", f"/payments/{payment_id}/refund", {"amount": amount, "notes": notes})


class MockGateway(PaymentGateway):
    """Deterministic fake used when no Razorpay keys are configured (never in production)."""

    provider = "mock"
    mock = True
    _orders: dict[str, dict[str, Any]] = {}
    _payments: dict[str, dict[str, Any]] = {}
    _lock = threading.Lock()

    def __init__(self) -> None:
        super().__init__("rzp_test_mock", MOCK_SECRET, MOCK_SECRET)

    def create_order(self, amount, currency, receipt, notes):
        oid = f"order_mock_{secrets.token_hex(7)}"
        with self._lock:
            self._orders[oid] = {"id": oid, "amount": amount, "currency": currency, "receipt": receipt}
        return dict(self._orders[oid])

    def simulate_payment(self, order_id: str, *, fail: bool = False) -> dict[str, Any]:
        with self._lock:
            order = self._orders.get(order_id)
            if order is None:
                raise GatewayError("Unknown mock order")
            pid = f"pay_mock_{secrets.token_hex(7)}"
            self._payments[pid] = {
                "id": pid, "order_id": order_id, "amount": order["amount"], "currency": order["currency"],
                "status": "failed" if fail else "captured", "refunded": 0,
            }
        return {"razorpay_order_id": order_id, "razorpay_payment_id": pid,
                "razorpay_signature": _hmac(self.key_secret, f"{order_id}|{pid}".encode()), "status": self._payments[pid]["status"]}

    def fetch_payment(self, payment_id):
        with self._lock:
            payment = self._payments.get(payment_id)
        if payment is None:
            raise GatewayError("Unknown payment")
        return dict(payment)

    def capture(self, payment_id, amount, currency):
        return self.fetch_payment(payment_id)

    def refund(self, payment_id, amount, notes):
        with self._lock:
            payment = self._payments.get(payment_id)
            if payment is None:
                raise GatewayError("Unknown payment")
            if payment["refunded"] + amount > payment["amount"]:
                raise GatewayError("Refund exceeds the captured amount")
            payment["refunded"] += amount
        return {"id": f"rfnd_mock_{secrets.token_hex(6)}", "amount": amount, "payment_id": payment_id}


def _tenant_keys(tenant) -> tuple[str, str, str] | None:
    ps = tenant.payment_settings or {}
    if ps.get("razorpay_key_id") and ps.get("razorpay_key_secret_enc"):
        webhook = decrypt_secret(ps["razorpay_webhook_secret_enc"]) if ps.get("razorpay_webhook_secret_enc") else ""
        return ps["razorpay_key_id"], decrypt_secret(ps["razorpay_key_secret_enc"]), webhook
    return None


def gateway_mode(tenant) -> str:
    if (tenant.payment_settings or {}).get("razorpay_key_id") and (tenant.payment_settings or {}).get("razorpay_key_secret_enc"):
        return "tenant"
    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET and not settings.RAZORPAY_MOCK:
        return "platform"
    return "unconfigured" if settings.is_production else "mock"


def get_gateway(tenant) -> PaymentGateway:
    mode = gateway_mode(tenant)
    if mode == "tenant":
        key_id, secret, webhook = _tenant_keys(tenant)  # type: ignore[misc]
        return RazorpayGateway(key_id, secret, webhook or settings.RAZORPAY_WEBHOOK_SECRET)
    if mode == "platform":
        return RazorpayGateway(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET, settings.RAZORPAY_WEBHOOK_SECRET)
    if mode == "mock":
        return MockGateway()
    raise ServiceUnavailable("Online payments are not configured for this store", code="payment_not_configured")
