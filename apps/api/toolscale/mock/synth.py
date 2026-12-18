from __future__ import annotations

import random
import re
import string
from datetime import datetime, timezone
from typing import Any


def rid(prefix: str = "", n: int = 12) -> str:
    return prefix + "".join(random.choices(string.ascii_uppercase + string.digits, k=n))


def synth(schema: dict[str, Any], name: str = "", depth: int = 0) -> Any:
    if not isinstance(schema, dict) or not schema:
        return rid("MOCK-", 8) if name.endswith("id") else None
    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]
    t = schema.get("type")
    if t == "object" or "properties" in schema:
        if depth > 3:
            return {}
        return {k: synth(v, k, depth + 1) for k, v in list((schema.get("properties") or {}).items())[:12]}
    if t == "array":
        return [synth(schema.get("items", {}), name, depth + 1)] if depth < 4 else []
    if t == "integer":
        return 1
    if t == "number":
        return 10.0
    if t == "boolean":
        return True
    fmt = schema.get("format", "")
    if "date" in fmt or name.endswith(("_time", "_date", "_at")):
        return datetime.now(timezone.utc).isoformat()
    if fmt == "email" or "email" in name:
        return "user@example.com"
    if fmt in ("uri", "url") or name in ("href", "url"):
        return "https://example.com/mock"
    if re.search(r"(^|_)(id|sid)$", name) or name == "id":
        return rid("MOCK", 10)
    if name in ("currency_code", "currency"):
        return "USD"
    if name == "value":
        return "10.00"
    return f"mock_{name}" if name else "mock"
