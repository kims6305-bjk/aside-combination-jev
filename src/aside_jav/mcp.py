"""Small stdio JSON-RPC MCP server with no third-party dependency."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .core import check_health
from .receipts import verify_receipts

INSTRUCTIONS = (
    "Offline tools for the aside-jav fail-closed browser-task kernel. Start with check_health; "
    "use verify_receipts to audit a receipt ledger. run_safe_browser_task needs browser and judgment "
    "adapters bound by an embedding Python host, so over this stdio server it always returns AJV_E_REQUEST_INVALID."
)

TOOLS = [
    {
        "name": "run_safe_browser_task",
        "title": "Run safe browser task",
        "description": (
            "Run a policy-gated, receipt-logged browser task (observe -> judge -> policy -> act -> verify completion). "
            "This standalone stdio server binds no browser or judgment adapter, so every call returns error "
            "AJV_E_REQUEST_INVALID (retryable=false) without touching a browser or writing receipts; embed the Python API "
            "aside_jav.run_safe_browser_task(request, browser, judgment) in a host to execute tasks. "
            "Use check_health to see whether adapters are configured."
        ),
        "inputSchema": {"type": "object", "required": ["request"], "properties": {"request": {
            "type": "object",
            "description": (
                "Task request object. Allowed keys: run_id (unique id, [A-Za-z0-9][A-Za-z0-9._-]{0,127}), goal "
                "(must include a non-empty 'completion' list of exact rules {path, op: eq|set_eq|normalized_eq|exists|absent, expected}), "
                "allowed_actions, forbidden_actions, sensitive_classes, budgets, browser_context, metadata, "
                "secret_handles (vault://, keychain:// or secret:// handles only, never raw secrets), dry_run (boolean). "
                "Not inspected by this stdio server."
            ),
        }}, "additionalProperties": False},
        "annotations": {"title": "Run safe browser task", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "check_health",
        "title": "Check health",
        "description": (
            "Self-test the receipt store and offline verifier: writes a 3-record probe ledger plus a tampered copy, checks the "
            "verifier accepts the first and rejects the second, then deletes both files. Returns {status: healthy|degraded|unhealthy, "
            "components, side_effect_actions: 0}; over this stdio server status is 'degraded' at best because no browser/judgment "
            "adapter is bound. Takes no browser actions and makes no network calls."
        ),
        "inputSchema": {"type": "object", "properties": {"receipt_dir": {
            "type": "string",
            "description": "Writable directory for the temporary probe files (created if missing). Default: <system temp dir>/aside-jav-health.",
        }}, "additionalProperties": False},
        "annotations": {"title": "Check health", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "verify_receipts",
        "title": "Verify receipts",
        "description": (
            "Verify a JSONL receipt ledger offline (read-only, no network): checks each record's hash chain, per-run sequence, "
            "required fields, secret leakage, event ordering, and that every run ends in exactly one terminal_result consistent "
            "with its completion_verdict. Returns {valid, records_checked, runs_checked, first_error_line, error_code, head_hash}; "
            "a missing or empty file yields valid=false. Use after run_safe_browser_task to audit what a host actually did."
        ),
        "inputSchema": {"type": "object", "required": ["path"], "properties": {"path": {
            "type": "string",
            "description": "Filesystem path (absolute or relative to the server's working directory) of the .jsonl receipt file to verify.",
        }}, "additionalProperties": False},
        "annotations": {"title": "Verify receipts", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]


def dispatch(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    if method == "notifications/initialized":
        return None
    request_id = message.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "aside-jav", "version": __version__}, "instructions": INSTRUCTIONS}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params", {})
        name, arguments = params.get("name"), params.get("arguments", {})
        if name == "check_health":
            value = check_health(arguments.get("receipt_dir"))
        elif name == "verify_receipts":
            value = verify_receipts(arguments.get("path", ""))
        elif name == "run_safe_browser_task":
            value = {"error_code": "AJV_E_REQUEST_INVALID", "message": "MCP host must bind browser and judgment adapters", "retryable": False}
        else:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Unknown tool"}}
        result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}], "structuredContent": value, "isError": bool(value.get("error_code"))}
    else:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def main() -> int:
    for line in sys.stdin:
        try:
            response = dispatch(json.loads(line))
            if response is not None:
                print(json.dumps(response, ensure_ascii=False), flush=True)
        except Exception:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": "Internal error"}}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
