from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone
from typing import Any


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def money(v: float, cur: str = "USD") -> dict[str, str]:
    return {"currency_code": cur, "value": f"{v:.2f}"}


class PayPalState:
    def __init__(self, today: date | None = None, seed: int = 42):
        self.today = today or datetime.now(timezone.utc).date()
        self.rng = random.Random(seed)
        self.tokens: dict[str, float] = {}
        self.orders: dict[str, dict[str, Any]] = {}
        self.captures: dict[str, dict[str, Any]] = {}
        self.refunds: dict[str, dict[str, Any]] = {}
        self.authorizations: dict[str, dict[str, Any]] = {}
        self.invoices: dict[str, dict[str, Any]] = {}
        self.disputes: dict[str, dict[str, Any]] = {}
        self.payouts: dict[str, dict[str, Any]] = {}
        self.transactions: list[dict[str, Any]] = []
        self.invoice_seq = 1000
        self.counter = 0
        self.seed()

    def nid(self, prefix: str) -> str:
        self.counter += 1
        return f"{prefix}{self.counter:06d}{self.rng.randint(1000, 9999)}"

    def add_txn(self, when: datetime, value: float, code: str, email: str, account: str, status: str = "S", ref: str = "") -> dict[str, Any]:
        t = {
            "transaction_info": {
                "transaction_id": self.nid("TXN"),
                "paypal_reference_id": ref,
                "transaction_event_code": code,
                "transaction_initiation_date": iso(when),
                "transaction_updated_date": iso(when),
                "transaction_amount": money(value),
                "fee_amount": money(-round(abs(value) * 0.029 + 0.30, 2) if value > 0 else 0.0),
                "transaction_status": status,
            },
            "payer_info": {"account_id": account, "email_address": email},
        }
        self.transactions.append(t)
        return t

    def seed(self) -> None:
        start = datetime.combine(self.today - timedelta(days=100), datetime.min.time(), tzinfo=timezone.utc)
        buyers = [("user_123", "user_123@example.com"), ("user_456", "sam@example.com"), ("user_789", "lee@example.com"), ("user_321", "kim@example.com")]
        for i in range(140):
            when = start + timedelta(days=self.rng.uniform(0, 100), hours=self.rng.uniform(0, 23))
            if when.date() > self.today:
                continue
            acc, email = self.rng.choice(buyers)
            r = self.rng.random()
            if r < 0.82:
                self.add_txn(when, round(self.rng.uniform(8, 450), 2), "T0006", email, acc)
            elif r < 0.92:
                self.add_txn(when, -round(self.rng.uniform(5, 80), 2), "T1107", email, acc)
            else:
                self.add_txn(when, -round(self.rng.uniform(20, 200), 2), "T0000", email, acc)
        self.transactions.sort(key=lambda t: t["transaction_info"]["transaction_initiation_date"])
        cap_time = iso(datetime.now(timezone.utc) - timedelta(days=3))
        self.captures["CAP-1001"] = {"id": "CAP-1001", "status": "COMPLETED", "amount": money(120.0), "final_capture": True, "create_time": cap_time, "update_time": cap_time, "refunded": 0.0}
        disputes = [
            ("PP-D-1001", "user_123", "Alex Rivera", "user_123@example.com", 89.0, "MERCHANDISE_OR_SERVICE_NOT_RECEIVED", "WAITING_FOR_SELLER_RESPONSE", "REQUIRED_ACTION", 6),
            ("PP-D-1002", "user_456", "Sam Patel", "sam@example.com", 42.5, "UNAUTHORISED", "RESOLVED", "RESOLVED", 40),
            ("PP-D-1003", "user_789", "Lee Chen", "lee@example.com", 150.0, "MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED", "UNDER_REVIEW", "UNDER_PAYPAL_REVIEW", 12),
        ]
        for did, payer, name, email, amt, reason, status, state, ago in disputes:
            t = iso(datetime.now(timezone.utc) - timedelta(days=ago))
            self.disputes[did] = {
                "dispute_id": did,
                "create_time": t,
                "update_time": t,
                "reason": reason,
                "status": status,
                "dispute_state": state,
                "dispute_amount": money(amt),
                "dispute_life_cycle_stage": "CHARGEBACK" if did == "PP-D-1003" else "INQUIRY",
                "dispute_channel": "INTERNAL",
                "disputed_transactions": [{"seller_transaction_id": self.nid("TXN"), "buyer": {"name": name, "payer_id": payer, "email": email}, "gross_amount": money(amt)}],
                "messages": [],
                "links": [{"href": f"/v1/customer/disputes/{did}", "rel": "self", "method": "GET"}],
            }
        for status, email, amt in (("PAID", "kim@example.com", 300.0), ("SENT", "sam@example.com", 75.0), ("DRAFT", "lee@example.com", 20.0)):
            inv = self.make_invoice({"detail": {"currency_code": "USD", "note": "seed"}, "primary_recipients": [{"billing_info": {"email_address": email}}], "items": [{"name": "Consulting", "quantity": "1", "unit_amount": money(amt)}]})
            inv["status"] = status

    def make_invoice(self, body: dict[str, Any]) -> dict[str, Any]:
        self.invoice_seq += 1
        iid = f"INV2-{self.rng.randint(1000, 9999)}-{self.invoice_seq}"
        detail = dict(body.get("detail") or {})
        cur = detail.get("currency_code", "USD")
        detail.setdefault("invoice_number", str(self.invoice_seq))
        detail.setdefault("invoice_date", self.today.isoformat())
        total = 0.0
        for it in body.get("items") or []:
            try:
                total += float(it.get("quantity", 1)) * float((it.get("unit_amount") or {}).get("value", 0))
            except (TypeError, ValueError):
                pass
        if not body.get("items") and isinstance(body.get("amount"), dict):
            try:
                total = float(body["amount"].get("value", 0))
            except (TypeError, ValueError):
                total = 0.0
        now = iso(datetime.now(timezone.utc))
        inv = {
            "id": iid,
            "status": "DRAFT",
            "detail": {**detail, "metadata": {"create_time": now}},
            "invoicer": body.get("invoicer") or {"email_address": "merchant@example.com"},
            "primary_recipients": body.get("primary_recipients") or [],
            "items": body.get("items") or [],
            "amount": {"currency_code": cur, "value": f"{total:.2f}"},
            "due_amount": {"currency_code": cur, "value": f"{total:.2f}"},
            "links": [{"href": f"/v2/invoicing/invoices/{iid}", "rel": "self", "method": "GET"}],
        }
        self.invoices[iid] = inv
        return inv
