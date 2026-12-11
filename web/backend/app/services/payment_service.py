"""Razorpay payment flow: create gateway order, verify signature, webhooks (idempotent), refunds.

An order is only marked paid after (a) a valid HMAC signature AND (b) the gateway itself reports the payment as
captured for the exact amount - or via a signed webhook. The browser's "success" callback alone is never enough.
"""
from __future__ import annotations

import json
import uuid
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from app.core.database import utcnow
from app.core.errors import BadRequest, Forbidden, NotFound, Unauthorized
from app.core.permissions import ORDERS_READ, ORDERS_REFUND
from app.models.order import Order
from app.models.payment import Payment, WebhookEvent
from app.repositories.sales import OrderRepository, PaymentRepository
from app.schemas.commerce import PaymentOrderOut, PaymentVerifyRequest, RefundRequest
from app.schemas.common import PageParams
from app.services.base import BaseService
from app.services.order_service import OrderService
from app.services.payment_gateway import MockGateway, PaymentGateway, get_gateway
from app.services.pricing import q


def to_minor(amount: Decimal) -> int:
    return int((q(amount) * 100).to_integral_value())


class PaymentService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = PaymentRepository(self.db, self.tenant_id)
        self.orders = OrderService(ctx, self.tenant_id)
        self.order_repo = OrderRepository(self.db, self.tenant_id)

    @property
    def gateway(self) -> PaymentGateway:
        return get_gateway(self.ctx.tenant)  # type: ignore[arg-type]

    # ------------------------------------------------------------ create gateway order
    def create_payment_order(self, order_id: uuid.UUID) -> PaymentOrderOut:
        cust = self.ctx.customer
        assert cust is not None
        order = self.order_repo.get(order_id)
        if order is None or order.customer_id != cust.id:
            raise NotFound("Order not found", code="order_not_found")
        if order.payment_method != "razorpay":
            raise BadRequest("This order is not an online-payment order", code="not_online_order")
        if order.status != "PENDING" or order.payment_status == "paid":
            raise BadRequest("This order cannot be paid", code="order_not_payable")
        gw = self.gateway
        payment = next((p for p in self.repo.for_order(order.id) if p.status == "created"), None)
        if payment is None:
            res = gw.create_order(to_minor(order.total), order.currency, order.order_number,
                                  {"tenant_id": str(self.tenant_id), "order_id": str(order.id)})
            payment = Payment(order_id=order.id, customer_id=cust.id, provider=gw.provider, provider_order_id=res["id"],
                              amount=order.total, currency=order.currency, status="created")
            self.repo.add(payment)
            self.audit("payment.order_created", "payment", None, {"order": order.order_number})
            self.db.commit()
        return PaymentOrderOut(payment_id=payment.id, provider=payment.provider, key_id=gw.key_id, provider_order_id=payment.provider_order_id,
                               amount=to_minor(payment.amount), currency=payment.currency, order_number=order.order_number, mock=gw.mock)

    def mock_pay(self, provider_order_id: str, fail: bool) -> dict:
        """Dev/test helper that plays the role of Razorpay Checkout when the mock gateway is active."""
        gw = self.gateway
        if not isinstance(gw, MockGateway):
            raise Forbidden("Only available with the mock gateway", code="mock_disabled")
        payment = self.repo.by_provider_order(provider_order_id)
        if payment is None or payment.customer_id != self.ctx.customer.id:  # type: ignore[union-attr]
            raise NotFound("Payment not found", code="payment_not_found")
        return gw.simulate_payment(provider_order_id, fail=fail)

    # ------------------------------------------------------------ verification (client callback)
    def verify(self, data: PaymentVerifyRequest) -> Order:
        cust = self.ctx.customer
        assert cust is not None
        payment = self.repo.by_provider_order(data.razorpay_order_id, for_update=True)
        if payment is None or payment.customer_id != cust.id:
            raise NotFound("Payment not found", code="payment_not_found")
        order = self.order_repo.get_detail(payment.order_id, for_update=True)
        assert order is not None
        if payment.status == "captured" and payment.provider_payment_id == data.razorpay_payment_id:
            return order  # idempotent replay
        gw = self.gateway
        if not gw.verify_signature(data.razorpay_order_id, data.razorpay_payment_id, data.razorpay_signature):
            self.audit("payment.signature_invalid", "payment", payment.id, {"order": order.order_number})
            self.db.commit()
            raise BadRequest("Payment signature verification failed", code="invalid_signature")
        remote = gw.fetch_payment(data.razorpay_payment_id)
        self._assert_remote_matches(payment, remote, data.razorpay_order_id)
        if remote.get("status") == "authorized":
            remote = gw.capture(data.razorpay_payment_id, to_minor(payment.amount), payment.currency)
        if remote.get("status") != "captured":
            self._record_failure(payment, order, "Payment was not captured")
            self.db.commit()
            raise BadRequest("Payment was not successful", code="payment_failed")
        payment.signature_verified = True
        self._capture(payment, order, data.razorpay_payment_id)
        self.db.commit()
        return order

    def _assert_remote_matches(self, payment: Payment, remote: dict, provider_order_id: str) -> None:
        if remote.get("order_id") != provider_order_id or int(remote.get("amount", -1)) != to_minor(payment.amount):
            self.audit("payment.mismatch", "payment", payment.id, {"remote_order": remote.get("order_id")})
            self.db.commit()
            raise BadRequest("Payment details do not match the order", code="payment_mismatch")

    def _capture(self, payment: Payment, order: Order, provider_payment_id: str) -> None:
        if payment.status in ("captured", "partially_refunded", "refunded"):
            return
        payment.status, payment.provider_payment_id, payment.paid_at, payment.failure_reason = "captured", provider_payment_id, utcnow(), None
        if order.status in ("CANCELLED",) or order.stock_state == "released":
            # Payment arrived after the reservation expired: keep the money recorded, flag for refund.
            order.payment_status = "paid"
            self.audit("payment.captured_after_cancel", "order", order.id, {"order": order.order_number})
            return
        self.orders.mark_paid(order)
        self.audit("payment.captured", "payment", payment.id, {"order": order.order_number, "amount": payment.amount})

    def _record_failure(self, payment: Payment, order: Order, reason: str) -> None:
        if payment.status == "created":
            payment.status = "failed"
            payment.failure_reason = reason[:255]
        if order.payment_status != "paid":
            order.payment_status = "failed"
        self.audit("payment.failed", "payment", payment.id, {"reason": reason})

    # ------------------------------------------------------------ webhook
    def handle_webhook(self, body: bytes, signature: str, event_id: str | None) -> str:
        """Tenant is taken from the URL slug (already resolved into ctx); authenticity from the HMAC signature."""
        gw = self.gateway
        if not gw.verify_webhook(body, signature):
            raise Unauthorized("Invalid webhook signature", code="invalid_signature")
        try:
            payload = json.loads(body)
        except ValueError:
            raise BadRequest("Malformed payload", code="invalid_payload")
        event_type = str(payload.get("event", ""))
        event_id = event_id or f"{event_type}:{payload.get('created_at', '')}:{json.dumps(payload.get('payload', {}), sort_keys=True)[:60]}"
        record = WebhookEvent(tenant_id=self.tenant_id, event_id=event_id[:100], event_type=event_type[:60], payload=payload)
        self.db.add(record)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            return "duplicate"  # already processed -> acknowledge so the gateway stops retrying

        entity = (payload.get("payload", {}).get("payment", {}) or {}).get("entity", {})
        provider_order_id = entity.get("order_id")
        payment = self.repo.by_provider_order(provider_order_id, for_update=True) if provider_order_id else None
        if payment is not None:
            order = self.order_repo.get_detail(payment.order_id, for_update=True)
            if order is not None:
                if event_type in ("payment.captured", "order.paid"):
                    if int(entity.get("amount", -1)) == to_minor(payment.amount):
                        payment.signature_verified = True
                        self._capture(payment, order, entity.get("id", ""))
                    else:
                        self.audit("payment.mismatch", "payment", payment.id, {"event": event_type})
                elif event_type == "payment.failed":
                    self._record_failure(payment, order, (entity.get("error_description") or "Payment failed"))
        record.processed_at = utcnow()
        self.db.commit()
        return "processed"

    # ------------------------------------------------------------ refunds
    def refund(self, order_id: uuid.UUID, data: RefundRequest) -> Payment:
        self.ctx.require(ORDERS_REFUND)
        order = self.order_repo.get_detail(order_id, for_update=True)
        if order is None:
            raise NotFound("Order not found", code="order_not_found")
        payment = next((p for p in self.repo.for_order(order.id) if p.status in ("captured", "partially_refunded")), None)
        if payment is None:
            raise BadRequest("There is no captured online payment to refund", code="nothing_to_refund")
        remaining = q(payment.amount - payment.refunded_amount)
        amount = q(data.amount) if data.amount is not None else remaining
        if amount <= 0 or amount > remaining:
            raise BadRequest(f"Refund must be between 0.01 and {remaining}", code="invalid_refund_amount")
        full = amount == remaining
        if full and order.status not in ("CANCELLED", "RETURNED"):
            raise BadRequest("Cancel the order (or process the return) before a full refund", code="refund_requires_cancel")
        if order.status == "PENDING":
            raise BadRequest("Pending orders cannot be refunded", code="invalid_refund")
        res = self.gateway.refund(payment.provider_payment_id or "", to_minor(amount), {"reason": data.reason[:100], "order": order.order_number})
        payment.refunded_amount = q(payment.refunded_amount + amount)
        payment.refund_reference = res.get("id")
        payment.status = "refunded" if full else "partially_refunded"
        order.payment_status = "refunded" if full else "partially_refunded"
        if full and order.status in ("CANCELLED", "RETURNED"):
            self.orders._transition(order, "REFUNDED", data.reason, internal=True)
        self.audit("payment.refunded", "payment", payment.id, {"order": order.order_number, "amount": amount, "reason": data.reason})
        self.db.commit()
        return payment

    # ------------------------------------------------------------ history
    def history(self, params: PageParams, order_id: uuid.UUID | None, status: str | None) -> tuple[list[Payment], int]:
        stmt = self.repo.query()
        if self.ctx.role == "customer":
            stmt = stmt.where(Payment.customer_id == self.ctx.customer.id)  # type: ignore[union-attr]
        else:
            self.ctx.require(ORDERS_READ)
        if order_id:
            stmt = stmt.where(Payment.order_id == order_id)
        if status:
            stmt = stmt.where(Payment.status == status)
        return self.repo.paginate(stmt.order_by(Payment.created_at.desc(), Payment.id), params)

