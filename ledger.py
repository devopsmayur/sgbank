"""Core banking ledger integration for PayFlow financial events."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Mapping, Optional, Protocol


class CoreBankingLedgerConfigurationError(RuntimeError):
    """Raised when PayFlow is asked to post without a configured ledger client."""


@dataclass(frozen=True)
class CoreBankingLedgerEntry:
    """A ledger event with a stable idempotency key for replay-safe posting."""

    event_type: str
    source: str
    payment_id: str
    amount: str
    status: str
    idempotency_key: str
    metadata: Mapping[str, str] = field(default_factory=dict)


class CoreBankingLedgerClient(Protocol):
    """Client abstraction for posting entries to the core banking ledger."""

    def post_entry(self, entry: CoreBankingLedgerEntry) -> None:
        """Post a ledger entry, using entry.idempotency_key for deduplication."""


_configured_client: Optional[CoreBankingLedgerClient] = None


def configure_core_banking_ledger_client(client: CoreBankingLedgerClient) -> None:
    """Configure the process-wide ledger client used by service defaults."""

    global _configured_client
    _configured_client = client


def get_core_banking_ledger_client() -> CoreBankingLedgerClient:
    if _configured_client is None:
        raise CoreBankingLedgerConfigurationError(
            "core banking ledger client is not configured"
        )
    return _configured_client


def refund_completed_entry(payment_id: str, amount: object) -> CoreBankingLedgerEntry:
    amount_text = _canonical_amount(amount)
    return CoreBankingLedgerEntry(
        event_type="refund.completed",
        source="payflow",
        payment_id=payment_id,
        amount=amount_text,
        status="completed",
        idempotency_key=f"payflow:refund.completed:{payment_id}:{amount_text}",
    )


def chargeback_opened_entry(payment_id: str, amount: object) -> CoreBankingLedgerEntry:
    amount_text = _canonical_amount(amount)
    return CoreBankingLedgerEntry(
        event_type="chargeback.opened",
        source="payflow",
        payment_id=payment_id,
        amount=amount_text,
        status="opened",
        idempotency_key=f"payflow:chargeback.opened:{payment_id}:{amount_text}",
    )


def _canonical_amount(amount: object) -> str:
    decimal_amount = Decimal(str(amount)).normalize()
    return format(decimal_amount, "f")
