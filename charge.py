"""Chargeback handling for the PayFlow payments service."""

from decimal import Decimal

from app.db import db
from app.framework import transactional
from app.gateway import webhook_event
from app.models import Chargeback, Payment


class ChargebackService:
    """Processes chargeback notifications delivered by the gateway webhook."""

    @transactional
    def process_chargeback(self, payment_id: str, amount: Decimal) -> Chargeback:
        payment = Payment.get(payment_id)
        if payment is None:
            raise ValueError(f"payment {payment_id} not found")

        chargeback = Chargeback(
            payment_id=payment_id,
            amount=amount,
            status="opened",
        )
        db.save(chargeback)
        payment.status = "charged_back"
        db.save(payment)
        return chargeback
