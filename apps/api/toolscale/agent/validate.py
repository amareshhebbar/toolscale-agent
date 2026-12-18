from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator


def coerce(value: Any, schema: dict[str, Any]) -> Any:
    if not isinstance(schema, dict):
        return value
    t = schema.get("type")
    if t == "object" and isinstance(value, dict):
        props = schema.get("properties", {})
        return {k: coerce(v, props.get(k, {})) for k, v in value.items()}
    if t == "array":
        if not isinstance(value, list):
            value = [value]
        return [coerce(v, schema.get("items", {})) for v in value]
    if t == "string" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.2f}" if isinstance(value, float) else str(value)
    if t == "integer" and isinstance(value, str) and value.lstrip("-").isdigit():
        return int(value)
    if t == "number" and isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    if t == "boolean" and isinstance(value, str) and value.lower() in ("true", "false"):
        return value.lower() == "true"
    return value


def clean_args(args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        return {}
    out: dict[str, Any] = {}
    for k in ("path", "query", "body"):
        v = args.get(k)
        if v in (None, {}, ""):
            continue
        if k in ("path", "query") and isinstance(v, dict):
            v = {a: b for a, b in v.items() if b not in (None, "")}
            if not v:
                continue
        out[k] = v
    return out


def validate_args(args: dict[str, Any], schema: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    args = coerce(clean_args(args), schema)
    errors = []
    for e in sorted(Draft202012Validator(schema).iter_errors(args), key=lambda e: list(e.path))[:6]:
        loc = ".".join(str(p) for p in e.path) or "(root)"
        errors.append(f"{loc}: {e.message[:200]}")
    allowed = set(schema.get("properties", {}).keys())
    for k in args:
        if k not in allowed:
            errors.append(f"{k}: this tool takes no '{k}' arguments")
    return args, errors
