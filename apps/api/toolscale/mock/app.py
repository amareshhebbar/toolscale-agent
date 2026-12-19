from __future__ import annotations

import os
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from toolscale.mock.paypal_state import PayPalState, iso, money
from toolscale.mock.synth import synth
from toolscale.registry.models import ToolSpec


def pp_error(status: int, name: str, message: str, details: list[dict[str, str]] | None = None) -> JSONResponse:
    body: dict[str, Any] = {"name": name, "message": message, "debug_id": uuid.uuid4().hex[:13]}
    if details:
        body["details"] = details
    return JSONResponse(body, status_code=status)


def unprocessable(field: str, issue: str, description: str) -> JSONResponse:
    return pp_error(422, "UNPROCESSABLE_ENTITY", "The requested action could not be performed, semantically incorrect, or failed business validation.", [{"field": field, "issue": issue, "description": description}])


def missing(field: str) -> JSONResponse:
    return pp_error(400, "INVALID_REQUEST", "Request is not well-formed, syntactically incorrect, or violates schema.", [{"field": field, "issue": "MISSING_REQUIRED_PARAMETER", "description": f"{field} is required"}])


def not_found(what: str) -> JSONResponse:
    return pp_error(404, "RESOURCE_NOT_FOUND", f"The specified resource does not exist: {what}", [{"issue": "INVALID_RESOURCE_ID", "description": "Specified resource ID does not exist."}])


def template_regex(path: str) -> re.Pattern[str]:
    return re.compile("^" + re.sub(r"\\\{[^}]+\\\}", r"[^/]+", re.escape(path.rstrip("/"))) + "/?$")


class SpecIndex:
    def __init__(self, tools: list[ToolSpec]):
        self.by_service: dict[str, list[tuple[re.Pattern[str], ToolSpec]]] = {}
        for t in sorted(tools, key=lambda t: -len(t.path.replace("{", "").replace("}", ""))):
            self.by_service.setdefault(t.service, []).append((template_regex(t.path), t))
        for svc in self.by_service:
            self.by_service[svc].sort(key=lambda x: (x[1].path.count("{"), -len(x[1].path)))

    def match(self, service: str, method: str, path: str) -> ToolSpec | None:
        for rx, t in self.by_service.get(service, []):
            if t.method == method and rx.match(path):
                return t
        return None


def check_required(tool: ToolSpec, query: dict[str, Any], body: Any) -> str | None:
    props = tool.params.get("properties", {})
    for name in props.get("query", {}).get("required", []):
        if name not in query:
            return f"query.{name}"
    if isinstance(body, dict):
        for name in props.get("body", {}).get("required", []):
            if name != "_raw" and name not in body:
                return f"body.{name}"
    elif "body" in tool.params.get("required", []) and body in (None, ""):
        return "body"
    return None


def create_app(specs_dir: str | None = None, today: date | None = None, tools: list[ToolSpec] | None = None) -> FastAPI:
    app = FastAPI(title="ToolScale mock APIs")
    state = {"pp": PayPalState(today)}
    if tools is None:
        specs = specs_dir or os.getenv("SPECS_DIR") or str(Path(__file__).resolve().parents[4] / "specs")
        try:
            from toolscale.registry.catalog import parse_all

            tools = parse_all(specs)
        except Exception:
            tools = []
    index = SpecIndex(tools)
    app.state.index = index
    app.state.calls = []

    def pp() -> PayPalState:
        return state["pp"]

    async def body_of(request: Request) -> Any:
        raw = await request.body()
        if not raw:
            return None
        ctype = request.headers.get("content-type", "")
        if "json" in ctype or raw[:1] in (b"{", b"["):
            try:
                return await request.json()
            except ValueError:
                return None
        form = await request.form()
        return {k: v for k, v in form.items()}

    def authed(request: Request) -> bool:
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer "):
            return False
        exp = pp().tokens.get(auth[7:])
        return bool(exp and exp > time.time())

    @app.middleware("http")
    async def log_calls(request: Request, call_next):
        response = await call_next(request)
        app.state.calls.append({"method": request.method, "path": request.url.path, "status": response.status_code})
        if len(app.state.calls) > 1000:
            app.state.calls = app.state.calls[-500:]
        return response

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "tools": sum(len(v) for v in index.by_service.values()), "services": sorted(index.by_service)}

    @app.post("/__mock__/reset")
    async def reset() -> dict[str, bool]:
        state["pp"] = PayPalState(today)
        return {"ok": True}

    @app.get("/__mock__/state")
    async def dump() -> dict[str, Any]:
        s = pp()
        return {"invoices": s.invoices, "captures": s.captures, "refunds": s.refunds, "payouts": s.payouts, "orders": s.orders, "disputes": s.disputes}

    @app.post("/v1/oauth2/token")
    async def token(request: Request):
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Basic "):
            return JSONResponse({"error": "invalid_client", "error_description": "Client Authentication failed"}, status_code=401)
        tok = "A21AA" + uuid.uuid4().hex + uuid.uuid4().hex[:20]
        pp().tokens[tok] = time.time() + 32400
        return {"scope": "https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/disputes/read-seller https://uri.paypal.com/services/payments/payment https://uri.paypal.com/services/reporting/search/read", "access_token": tok, "token_type": "Bearer", "app_id": "APP-80W284485P519543T", "expires_in": 32400, "nonce": uuid.uuid4().hex}

    def guard(request: Request) -> JSONResponse | None:
        if not authed(request):
            return JSONResponse({"error": "invalid_token", "error_description": "Token signature verification failed"}, status_code=401)
        return None

    @app.post("/v2/checkout/orders")
    async def orders_create(request: Request):
        if (g := guard(request)):
            return g
        b = await body_of(request) or {}
        if not b.get("intent"):
            return missing("intent")
        pus = b.get("purchase_units") or []
        if not pus or not (pus[0].get("amount") or {}).get("value"):
            return missing("purchase_units[0].amount")
        oid = pp().nid("ORD")
        now = iso(datetime.now(timezone.utc))
        o = {"id": oid, "intent": b["intent"], "status": "CREATED", "purchase_units": pus, "create_time": now, "links": [{"href": f"https://www.sandbox.paypal.com/checkoutnow?token={oid}", "rel": "approve", "method": "GET"}, {"href": f"/v2/checkout/orders/{oid}", "rel": "self", "method": "GET"}]}
        card = (b.get("payment_source") or {}).get("card")
        if card:
            if not card.get("number") or not card.get("expiry"):
                return missing("payment_source.card.number")
            if b["intent"] == "CAPTURE":
                amt = pus[0]["amount"]
                cid = pp().nid("CAP")
                cap = {"id": cid, "status": "COMPLETED", "amount": {"currency_code": amt.get("currency_code", "USD"), "value": amt["value"]}, "final_capture": True, "create_time": now, "update_time": now, "refunded": 0.0}
                pp().captures[cid] = cap
                pp().add_txn(datetime.now(timezone.utc), float(amt["value"]), "T0006", "buyer@example.com", "BUYER1", ref=oid)
                o["status"] = "COMPLETED"
                o["purchase_units"][0]["payments"] = {"captures": [{k: v for k, v in cap.items() if k != "refunded"}]}
                o["links"] = [l for l in o["links"] if l["rel"] == "self"]
        pp().orders[oid] = o
        return JSONResponse(o, status_code=201)

    @app.get("/v2/checkout/orders/{oid}")
    async def orders_get(oid: str, request: Request):
        if (g := guard(request)):
            return g
        o = pp().orders.get(oid)
        return o if o else not_found(oid)

    @app.post("/v2/checkout/orders/{oid}/capture")
    async def orders_capture(oid: str, request: Request):
        if (g := guard(request)):
            return g
        o = pp().orders.get(oid)
        if not o:
            return not_found(oid)
        if o["status"] == "COMPLETED":
            return unprocessable("", "ORDER_ALREADY_CAPTURED", "Order already captured.")
        amt = o["purchase_units"][0]["amount"]
        cid = pp().nid("CAP")
        now = iso(datetime.now(timezone.utc))
        cap = {"id": cid, "status": "COMPLETED", "amount": {"currency_code": amt.get("currency_code", "USD"), "value": amt["value"]}, "final_capture": True, "create_time": now, "update_time": now, "refunded": 0.0}
        pp().captures[cid] = cap
        pp().add_txn(datetime.now(timezone.utc), float(amt["value"]), "T0006", "buyer@example.com", "BUYER1", ref=oid)
        o["status"] = "COMPLETED"
        o["purchase_units"][0]["payments"] = {"captures": [cap]}
        return JSONResponse(o, status_code=201)

    @app.get("/v2/payments/captures/{cid}")
    async def capture_get(cid: str, request: Request):
        if (g := guard(request)):
            return g
        c = pp().captures.get(cid)
        return {k: v for k, v in c.items() if k != "refunded"} if c else not_found(cid)

    @app.post("/v2/payments/captures/{cid}/refund")
    async def capture_refund(cid: str, request: Request):
        if (g := guard(request)):
            return g
        c = pp().captures.get(cid)
        if not c:
            return not_found(cid)
        b = await body_of(request) or {}
        total = float(c["amount"]["value"])
        left = round(total - c["refunded"], 2)
        amt = left
        if isinstance(b.get("amount"), dict) and b["amount"].get("value"):
            try:
                amt = float(b["amount"]["value"])
            except ValueError:
                return unprocessable("/amount/value", "INVALID_PARAMETER_VALUE", "amount must be a number string")
        if amt <= 0 or amt > left + 1e-9:
            return unprocessable("/amount/value", "REFUND_AMOUNT_EXCEEDED", f"The refund amount must be less than or equal to the remaining {left:.2f}.")
        rid = pp().nid("REF")
        now = iso(datetime.now(timezone.utc))
        ref = {"id": rid, "status": "COMPLETED", "amount": money(amt, c["amount"]["currency_code"]), "note_to_payer": b.get("note_to_payer", ""), "create_time": now, "update_time": now, "links": [{"href": f"/v2/payments/refunds/{rid}", "rel": "self", "method": "GET"}]}
        pp().refunds[rid] = ref
        c["refunded"] = round(c["refunded"] + amt, 2)
        c["status"] = "REFUNDED" if c["refunded"] >= total else "PARTIALLY_REFUNDED"
        pp().add_txn(datetime.now(timezone.utc), -amt, "T1107", "buyer@example.com", "BUYER1", ref=cid)
        return JSONResponse(ref, status_code=201)

    @app.get("/v2/payments/refunds/{rid}")
    async def refund_get(rid: str, request: Request):
        if (g := guard(request)):
            return g
        r = pp().refunds.get(rid)
        return r if r else not_found(rid)

    @app.post("/v2/invoicing/invoices")
    async def inv_create(request: Request):
        if (g := guard(request)):
            return g
        b = await body_of(request) or {}
        if not (b.get("detail") or {}).get("currency_code"):
            return missing("detail.currency_code")
        for i, it in enumerate(b.get("items") or []):
            if not it.get("name") or not (it.get("unit_amount") or {}).get("value"):
                return missing(f"items[{i}].name/unit_amount")
        inv = pp().make_invoice(b)
        return JSONResponse(inv, status_code=201)

    @app.get("/v2/invoicing/invoices")
    async def inv_list(request: Request):
        if (g := guard(request)):
            return g
        page = int(request.query_params.get("page", 1))
        size = min(int(request.query_params.get("page_size", 20)), 100)
        items = list(pp().invoices.values())[::-1]
        return {"items": items[(page - 1) * size : page * size], "total_items": len(items), "total_pages": max(1, -(-len(items) // size))}

    @app.post("/v2/invoicing/search-invoices")
    async def inv_search(request: Request):
        if (g := guard(request)):
            return g
        b = await body_of(request) or {}
        items = list(pp().invoices.values())
        if b.get("status"):
            st = b["status"] if isinstance(b["status"], list) else [b["status"]]
            items = [i for i in items if i["status"] in st]
        if b.get("recipient_email"):
            items = [i for i in items if any((r.get("billing_info") or {}).get("email_address") == b["recipient_email"] for r in i["primary_recipients"])]
        return {"items": items, "total_items": len(items), "total_pages": 1}

    @app.post("/v2/invoicing/generate-next-invoice-number")
    async def inv_number(request: Request):
        if (g := guard(request)):
            return g
        return {"invoice_number": str(pp().invoice_seq + 1)}

    @app.get("/v2/invoicing/invoices/{iid}")
    async def inv_get(iid: str, request: Request):
        if (g := guard(request)):
            return g
        inv = pp().invoices.get(iid)
        return inv if inv else not_found(iid)

    @app.post("/v2/invoicing/invoices/{iid}/send")
    async def inv_send(iid: str, request: Request):
        if (g := guard(request)):
            return g
        inv = pp().invoices.get(iid)
        if not inv:
            return not_found(iid)
        if inv["status"] != "DRAFT":
            return unprocessable("", "INVALID_INVOICE_STATUS", f"Invoice in {inv['status']} status cannot be sent.")
        if not inv["primary_recipients"]:
            return unprocessable("/primary_recipients", "RECIPIENT_MISSING", "Invoice must have at least one recipient email to be sent.")
        inv["status"] = "SENT"
        inv["detail"]["metadata"]["last_sent_time"] = iso(datetime.now(timezone.utc))
        return {"href": f"https://www.sandbox.paypal.com/invoice/p/#{iid}", "rel": "payer-view", "method": "GET"}

    @app.post("/v2/invoicing/invoices/{iid}/remind")
    async def inv_remind(iid: str, request: Request):
        if (g := guard(request)):
            return g
        inv = pp().invoices.get(iid)
        if not inv:
            return not_found(iid)
        if inv["status"] not in ("SENT", "UNPAID", "PARTIALLY_PAID"):
            return unprocessable("", "INVALID_INVOICE_STATUS", "Reminders can only be sent for sent invoices.")
        return Response(status_code=204)

    @app.post("/v2/invoicing/invoices/{iid}/cancel")
    async def inv_cancel(iid: str, request: Request):
        if (g := guard(request)):
            return g
        inv = pp().invoices.get(iid)
        if not inv:
            return not_found(iid)
        if inv["status"] not in ("SENT", "UNPAID", "PARTIALLY_PAID"):
            return unprocessable("", "INVALID_INVOICE_STATUS", f"Invoice in {inv['status']} status cannot be cancelled.")
        inv["status"] = "CANCELLED"
        return Response(status_code=204)

    @app.delete("/v2/invoicing/invoices/{iid}")
    async def inv_delete(iid: str, request: Request):
        if (g := guard(request)):
            return g
        inv = pp().invoices.get(iid)
        if not inv:
            return not_found(iid)
        if inv["status"] != "DRAFT":
            return unprocessable("", "INVALID_INVOICE_STATUS", "Only draft invoices can be deleted.")
        del pp().invoices[iid]
        return Response(status_code=204)

    @app.get("/v1/customer/disputes")
    async def disputes_list(request: Request):
        if (g := guard(request)):
            return g
        q = request.query_params
        items = list(pp().disputes.values())
        if q.get("dispute_state"):
            states = q["dispute_state"].split(",")
            items = [d for d in items if d["dispute_state"] in states]
        if q.get("start_time"):
            items = [d for d in items if d["create_time"] >= q["start_time"]]
        if q.get("disputed_transaction_id"):
            items = [d for d in items if any(t["seller_transaction_id"] == q["disputed_transaction_id"] for t in d["disputed_transactions"])]
        return {"items": items, "links": [{"href": "/v1/customer/disputes", "rel": "self", "method": "GET"}]}

    @app.get("/v1/customer/disputes/{did}")
    async def disputes_get(did: str, request: Request):
        if (g := guard(request)):
            return g
        d = pp().disputes.get(did)
        return d if d else not_found(did)

    @app.post("/v1/customer/disputes/{did}/accept-claim")
    async def disputes_accept(did: str, request: Request):
        if (g := guard(request)):
            return g
        d = pp().disputes.get(did)
        if not d:
            return not_found(did)
        if d["status"] == "RESOLVED":
            return unprocessable("", "DISPUTE_ALREADY_RESOLVED", "Dispute is already resolved.")
        d["status"] = "RESOLVED"
        d["dispute_state"] = "RESOLVED"
        return {"links": [{"href": f"/v1/customer/disputes/{did}", "rel": "self", "method": "GET"}]}

    @app.post("/v1/customer/disputes/{did}/send-message")
    async def disputes_msg(did: str, request: Request):
        if (g := guard(request)):
            return g
        d = pp().disputes.get(did)
        if not d:
            return not_found(did)
        b = await body_of(request) or {}
        if not b.get("message"):
            return missing("message")
        d["messages"].append({"posted_by": "SELLER", "content": b["message"], "time_posted": iso(datetime.now(timezone.utc))})
        return {"links": [{"href": f"/v1/customer/disputes/{did}", "rel": "self", "method": "GET"}]}

    @app.get("/v1/reporting/transactions")
    async def txn_search(request: Request):
        if (g := guard(request)):
            return g
        q = request.query_params
        if not q.get("start_date"):
            return missing("start_date")
        if not q.get("end_date"):
            return missing("end_date")
        try:
            s = datetime.fromisoformat(q["start_date"].replace("Z", "+00:00"))
            e = datetime.fromisoformat(q["end_date"].replace("Z", "+00:00"))
        except ValueError:
            return pp_error(400, "INVALID_REQUEST", "Request is not well-formed.", [{"field": "start_date", "issue": "INVALID_DATE_FORMAT", "description": "Use ISO 8601 like 2024-01-01T00:00:00-0000"}])
        if s.tzinfo is None:
            s = s.replace(tzinfo=timezone.utc)
        if e.tzinfo is None:
            e = e.replace(tzinfo=timezone.utc)
        if e - s > timedelta(days=31):
            return pp_error(400, "INVALID_REQUEST", "Request is not well-formed.", [{"field": "end_date", "issue": "INVALID_DATE_RANGE", "description": "Date range is greater than 31 days"}])
        rows = [t for t in pp().transactions if s <= datetime.fromisoformat(t["transaction_info"]["transaction_initiation_date"].replace("Z", "+00:00")) <= e]
        if q.get("transaction_type"):
            rows = [t for t in rows if t["transaction_info"]["transaction_event_code"] == q["transaction_type"]]
        page = int(q.get("page", 1))
        size = min(int(q.get("page_size", 100)), 500)
        return {"transaction_details": rows[(page - 1) * size : page * size], "account_number": "MOCKACCT001", "start_date": q["start_date"], "end_date": q["end_date"], "last_refreshed_datetime": iso(datetime.now(timezone.utc)), "page": page, "total_items": len(rows), "total_pages": max(1, -(-len(rows) // size))}

    @app.get("/v1/reporting/balances")
    async def balances(request: Request):
        if (g := guard(request)):
            return g
        total = round(sum(float(t["transaction_info"]["transaction_amount"]["value"]) for t in pp().transactions), 2)
        return {"balances": [{"currency": "USD", "primary": True, "total_balance": money(total), "available_balance": money(total), "withheld_balance": money(0.0)}], "account_id": "MOCKACCT001", "as_of_time": iso(datetime.now(timezone.utc))}

    @app.post("/v1/payments/payouts")
    async def payouts_create(request: Request):
        if (g := guard(request)):
            return g
        b = await body_of(request) or {}
        if not b.get("sender_batch_header"):
            return missing("sender_batch_header")
        items = b.get("items") or []
        if not items:
            return missing("items")
        bid = pp().nid("PB")
        total = 0.0
        out_items = []
        for it in items:
            v = float((it.get("amount") or {}).get("value", 0))
            total += v
            out_items.append({"payout_item_id": pp().nid("PI"), "transaction_status": "SUCCESS", "payout_item": it})
            pp().add_txn(datetime.now(timezone.utc), -v, "T0000", it.get("receiver", ""), "PAYOUT")
        pb = {"batch_header": {"payout_batch_id": bid, "batch_status": "SUCCESS", "sender_batch_header": b["sender_batch_header"], "amount": money(total)}, "items": out_items, "links": [{"href": f"/v1/payments/payouts/{bid}", "rel": "self", "method": "GET"}]}
        pp().payouts[bid] = pb
        return JSONResponse({"batch_header": {**pb["batch_header"], "batch_status": "PENDING"}, "links": pb["links"]}, status_code=201)

    @app.get("/v1/payments/payouts/{bid}")
    async def payouts_get(bid: str, request: Request):
        if (g := guard(request)):
            return g
        p = pp().payouts.get(bid)
        return p if p else not_found(bid)

    @app.api_route("/svc/{service}/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def generic_service(service: str, full_path: str, request: Request):
        tool = index.match(service, request.method, "/" + full_path)
        if not tool:
            return JSONResponse({"error": {"type": "not_found", "message": f"no {service} operation for {request.method} /{full_path}"}}, status_code=404)
        body = await body_of(request)
        miss = check_required(tool, dict(request.query_params), body)
        if miss:
            return JSONResponse({"error": {"type": "invalid_request_error", "message": f"Missing required param: {miss}", "param": miss}}, status_code=400)
        data = synth(tool.response_schema) if tool.response_schema else {"ok": True}
        if isinstance(data, dict):
            data.setdefault("mock", True)
            data.setdefault("operation", tool.name)
        return JSONResponse(data, status_code=201 if request.method == "POST" else 200)

    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def generic_paypal(full_path: str, request: Request):
        if (g := guard(request)):
            return g
        tool = index.match("paypal", request.method, "/" + full_path)
        if not tool:
            return pp_error(404, "RESOURCE_NOT_FOUND", f"No mock for {request.method} /{full_path}")
        body = await body_of(request)
        miss = check_required(tool, dict(request.query_params), body)
        if miss:
            return missing(miss)
        if request.method == "DELETE":
            return Response(status_code=204)
        data = synth(tool.response_schema) if tool.response_schema else {}
        if isinstance(data, dict):
            data["mock"] = True
        return JSONResponse(data, status_code=201 if request.method == "POST" else 200)

    return app



def app_factory() -> FastAPI:
    return create_app()
