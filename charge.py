"""Chargeback handling for the PayFlow payments service."""

from __future__ import annotations

from decimal import Decimal

from app.db import db
from app.framework import transactional
from app.gateway import webhook_event
from app.models import Chargeback, Payment

from ledger import (
    CoreBankingLedgerClient,
    chargeback_opened_entry,
    get_core_banking_ledger_client,
)


class ChargebackService:
    """Processes chargeback notifications delivered by the gateway webhook."""

    def __init__(self, ledger_client: CoreBankingLedgerClient | None = None) -> None:
        self.ledger_client = ledger_client or get_core_banking_ledger_client()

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
        self.ledger_client.post_entry(chargeback_opened_entry(payment_id, amount))
        return chargeback
