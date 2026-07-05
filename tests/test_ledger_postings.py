import importlib
import sys
import types
import unittest
from decimal import Decimal

from ledger import CoreBankingLedgerConfigurationError


class RecordingLedgerClient:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail
        self.entries = []
        self.post_attempts = []

    def post_entry(self, entry):
        if self.should_fail:
            raise RuntimeError("ledger unavailable")
        self.post_attempts.append(entry)
        posted_keys = {saved.idempotency_key for saved in self.entries}
        if entry.idempotency_key not in posted_keys:
            self.entries.append(entry)


class LedgerPostingTests(unittest.TestCase):
    def setUp(self):
        self.db = install_fake_app_modules()
        self.refund_module = reload_module("refund")
        self.charge_module = reload_module("charge")

    def tearDown(self):
        for module_name in [
            "refund",
            "charge",
            "app",
            "app.db",
            "app.framework",
            "app.gateway",
            "app.models",
        ]:
            sys.modules.pop(module_name, None)

    def test_completed_refunds_are_posted_to_core_banking_ledger(self):
        ledger_client = RecordingLedgerClient()
        self.refund_module.RefundService(ledger_client).process_refund("pay_123", 10.00)

        self.assertEqual("refund.completed", ledger_client.entries[0].event_type)
        self.assertEqual("completed", ledger_client.entries[0].status)
        self.assertEqual(
            "payflow:refund.completed:pay_123:10",
            ledger_client.entries[0].idempotency_key,
        )

    def test_opened_chargebacks_are_posted_to_core_banking_ledger(self):
        ledger_client = RecordingLedgerClient()
        self.charge_module.ChargebackService(ledger_client).process_chargeback(
            "pay_123",
            Decimal("42.00"),
        )

        self.assertEqual("chargeback.opened", ledger_client.entries[0].event_type)
        self.assertEqual("opened", ledger_client.entries[0].status)
        self.assertEqual(
            "payflow:chargeback.opened:pay_123:42",
            ledger_client.entries[0].idempotency_key,
        )
        self.assertEqual("charged_back", FakePayment.records["pay_123"].status)

    def test_refund_replays_do_not_double_post_to_the_ledger(self):
        ledger_client = RecordingLedgerClient()
        service = self.refund_module.RefundService(ledger_client)

        service.process_refund("pay_123", Decimal("10.00"))
        service.process_refund("pay_123", Decimal("10.0"))

        self.assertEqual(1, len(ledger_client.entries))
        self.assertEqual(
            ledger_client.post_attempts[0].idempotency_key,
            ledger_client.post_attempts[1].idempotency_key,
        )

    def test_chargeback_replays_do_not_double_post_to_the_ledger(self):
        ledger_client = RecordingLedgerClient()
        service = self.charge_module.ChargebackService(ledger_client)

        service.process_chargeback("pay_123", Decimal("42.00"))
        service.process_chargeback("pay_123", Decimal("42.0"))

        self.assertEqual(1, len(ledger_client.entries))
        self.assertEqual(
            ledger_client.post_attempts[0].idempotency_key,
            ledger_client.post_attempts[1].idempotency_key,
        )

    def test_ledger_failure_is_not_silently_ignored(self):
        service = self.refund_module.RefundService(
            RecordingLedgerClient(should_fail=True)
        )

        with self.assertRaisesRegex(RuntimeError, "ledger unavailable"):
            service.process_refund("pay_123", 10.00)

    def test_service_requires_a_configured_default_ledger_client(self):
        with self.assertRaises(CoreBankingLedgerConfigurationError):
            self.refund_module.RefundService()


class FakeDb:
    def __init__(self):
        self.saved = []

    def save(self, obj):
        self.saved.append(obj)


class FakePayment:
    records = {}

    def __init__(self, payment_id, status="captured"):
        self.payment_id = payment_id
        self.status = status

    @classmethod
    def get(cls, payment_id):
        return cls.records.get(payment_id)


class FakeRefund:
    def __init__(self, payment_id, amount, status):
        self.payment_id = payment_id
        self.amount = amount
        self.status = status


class FakeChargeback:
    def __init__(self, payment_id, amount, status):
        self.payment_id = payment_id
        self.amount = amount
        self.status = status


def install_fake_app_modules():
    FakePayment.records = {"pay_123": FakePayment("pay_123")}
    fake_db = FakeDb()

    app_module = types.ModuleType("app")
    db_module = types.ModuleType("app.db")
    framework_module = types.ModuleType("app.framework")
    gateway_module = types.ModuleType("app.gateway")
    models_module = types.ModuleType("app.models")

    db_module.db = fake_db
    framework_module.transactional = lambda func: func
    gateway_module.webhook_event = object()
    models_module.Payment = FakePayment
    models_module.Refund = FakeRefund
    models_module.Chargeback = FakeChargeback

    sys.modules["app"] = app_module
    sys.modules["app.db"] = db_module
    sys.modules["app.framework"] = framework_module
    sys.modules["app.gateway"] = gateway_module
    sys.modules["app.models"] = models_module
    return fake_db


def reload_module(module_name):
    sys.modules.pop(module_name, None)
    return importlib.import_module(module_name)


if __name__ == "__main__":
    unittest.main()
