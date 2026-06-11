"""Refund processing for the PayFlow payments service."""

from app.db import db
from app.framework import transactional
from app.models import Payment, Refund


class RefundService:
    """Handles customer refunds against captured payments."""

    @transactional
    def process_refund(self, payment_id: str, amount: float) -> Refund:
        payment = Payment.get(payment_id)
        if payment is None:
            raise ValueError(f"payment {payment_id} not found")

        refund = Refund(
            payment_id=payment_id,
            amount=amount,
            status="completed",
        )
        db.save(refund)
        return refund


class ChargebackService:
    @transactional
    def process_chargeback(self, payment_id: str, amount: Decimal) -> Chargeback:
        payment = Payment.get(payment_id)
        if payment is None:
            raise ValueError(f"payment {payment_id} not found")

        chargeback = Chargeback(payment_id=payment_id, amount=amount, status="opened")
        db.save(chargeback)
        payment.status = "charged_back"
        db.save(payment)
        return chargeback
