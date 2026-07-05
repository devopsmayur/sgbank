"""Refund processing for the PayFlow payments service."""

from __future__ import annotations

from app.db import db
from app.framework import transactional
from app.models import Payment, Refund

from ledger import (
    CoreBankingLedgerClient,
    get_core_banking_ledger_client,
    refund_completed_entry,
)


class RefundService:
    """Handles customer refunds against captured payments."""

    def __init__(self, ledger_client: CoreBankingLedgerClient | None = None) -> None:
        self.ledger_client = ledger_client or get_core_banking_ledger_client()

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
        self.ledger_client.post_entry(refund_completed_entry(payment_id, amount))
        return refund
