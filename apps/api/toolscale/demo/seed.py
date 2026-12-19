from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from toolscale.deps import Deps

log = logging.getLogger("toolscale.seed")
KEY = "demo:data"

INVOICES = [
    ("sam@example.com", "Logo design", "120.00", False),
    ("lee@example.com", "Website audit", "80.00", False),
    ("kim@example.com", "Monthly consulting", "250.00", True),
]
ORDERS = [("Hoodie", "45.00"), ("Coffee beans", "18.50")]


def mode_key(deps: Deps) -> str:
    return f"{KEY}:{deps.settings.paypal_mode}"


async def load_demo(deps: Deps) -> dict[str, Any]:
    data = await deps.cache.get(mode_key(deps))
    if data:
        return data
    p = Path(deps.settings.data_dir) / f"demo_{deps.settings.paypal_mode}.json"
    if p.exists():
        try:
            return json.loads(p.read_text())
        except ValueError:
            return {}
    return {}


async def save_demo(deps: Deps, data: dict[str, Any]) -> None:
    await deps.cache.set(mode_key(deps), data, ttl=0)
    p = Path(deps.settings.data_dir) / f"demo_{deps.settings.paypal_mode}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1))


async def call(deps: Deps, tool_id: str, args: dict[str, Any]) -> tuple[bool, Any, str]:
    tool = deps.index.tools.get(tool_id)
    if tool is None:
        return False, None, f"tool {tool_id} not in registry"
    res = await deps.executor.run(tool, args, {"user_id": "seed", "run_id": "seed"}, idempotency_key=uuid.uuid4().hex)
    return res.ok, res.data, res.error


def find_capture(order: Any) -> str:
    try:
        for pu in order.get("purchase_units", []):
            for cap in (pu.get("payments") or {}).get("captures", []):
                if cap.get("id"):
                    return cap["id"]
    except AttributeError:
        return ""
    return ""


async def seed(deps: Deps) -> dict[str, Any]:
    s = deps.settings
    data: dict[str, Any] = {"mode": s.paypal_mode, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "draft_invoices": [], "sent_invoices": [], "captures": [], "orders": [], "errors": []}
    for email, item, value, send in INVOICES:
        body = {
            "detail": {"currency_code": "USD", "note": "ToolScale demo invoice", "payment_term": {"term_type": "NET_10"}},
            "primary_recipients": [{"billing_info": {"email_address": email}}],
            "items": [{"name": item, "quantity": "1", "unit_amount": {"currency_code": "USD", "value": value}, "unit_of_measure": "QUANTITY"}],
        }
        ok, inv, err = await call(deps, "paypal.invoices_create", {"body": body})
        if not ok:
            data["errors"].append(f"create invoice: {err}")
            continue
        iid = inv.get("id") or str(inv.get("href", "")).rstrip("/").split("/")[-1]
        if not iid:
            data["errors"].append("create invoice: no id in response")
            continue
        if send:
            ok, _, err = await call(deps, "paypal.invoices_send", {"path": {"invoice_id": iid}, "body": {"send_to_invoicer": False}})
            if ok:
                data["sent_invoices"].append(iid)
            else:
                data["errors"].append(f"send invoice: {err}")
                data["draft_invoices"].append(iid)
        else:
            data["draft_invoices"].append(iid)
    for name, value in ORDERS:
        body: dict[str, Any] = {"intent": "CAPTURE", "purchase_units": [{"description": name, "amount": {"currency_code": "USD", "value": value}}]}
        card = s.sandbox_test_card if s.paypal_mode == "sandbox" else (s.sandbox_test_card or "4111111111111111")
        if card:
            body["payment_source"] = {"card": {"number": card, "expiry": s.sandbox_card_expiry, "name": "Demo Buyer", "billing_address": {"address_line_1": "1 Main St", "admin_area_2": "San Jose", "admin_area_1": "CA", "postal_code": "95131", "country_code": "US"}}}
        ok, order, err = await call(deps, "paypal.orders_create", {"body": body})
        if not ok:
            data["errors"].append(f"create order: {err}")
            continue
        oid = order.get("id", "")
        data["orders"].append({"id": oid, "status": order.get("status"), "approve": next((l["href"] for l in order.get("links", []) if l.get("rel") in ("approve", "payer-action")), "")})
        cap = find_capture(order)
        if not cap and card and order.get("status") in ("APPROVED", "CREATED"):
            ok, captured, err = await call(deps, "paypal.orders_capture", {"path": {"id": oid}})
            cap = find_capture(captured) if ok else ""
            if not ok:
                data["errors"].append(f"capture order: {err}")
        if cap:
            data["captures"].append(cap)
    if not s.sandbox_test_card and s.paypal_mode == "sandbox":
        data["errors"].append("SANDBOX_TEST_CARD is empty, so no captures were created. Orders need buyer approval in the browser.")
    await save_demo(deps, data)
    log.info("demo seed done: %d drafts, %d sent, %d captures, %d errors", len(data["draft_invoices"]), len(data["sent_invoices"]), len(data["captures"]), len(data["errors"]))
    for e in data["errors"]:
        log.warning("seed: %s", e)
    return data


async def ensure_seed(deps: Deps) -> None:
    try:
        if not await load_demo(deps):
            await seed(deps)
    except Exception as e:
        log.warning("seed failed: %s", e)
