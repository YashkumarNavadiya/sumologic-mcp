from __future__ import annotations

import base64
import json
import logging
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger("sumologic_mcp")


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return {"name": name, "description": description, "inputSchema": schema}


TOOLS: list[dict[str, Any]] = [
    _tool("sumo_status", "Check Sumo Logic API connectivity and account health", {}),
    _tool(
        "sumo_search",
        "Log search jobs: create_job, job_status, job_records, job_messages",
        {
            "action": {"type": "string", "enum": ["create_job", "job_status", "job_records", "job_messages"]},
            "params": {"type": "object", "default": {}},
        },
        ["action"],
    ),
    _tool(
        "sumo_admin",
        "Inspect collectors & monitors: list_collectors, list_sources, list_monitors",
        {
            "action": {"type": "string", "enum": ["list_collectors", "list_sources", "list_monitors"]},
            "params": {"type": "object", "default": {}},
        },
        ["action"],
    ),
]


def _get_config() -> tuple[str, dict[str, str], ssl.SSLContext]:
    base_url = os.environ.get("SUMO_API_URL", "https://api.sumologic.com/api").strip().rstrip("/")
    if not base_url.startswith("https://"):
        raise ValueError("SUMO_API_URL must start with https://")
    access_id = os.environ.get("SUMO_ACCESS_ID", "").strip()
    access_key = os.environ.get("SUMO_ACCESS_KEY", "").strip()
    if not access_id or not access_key:
        raise RuntimeError("SUMO_ACCESS_ID and SUMO_ACCESS_KEY must be set")
    creds = base64.b64encode(f"{access_id}:{access_key}".encode("utf-8")).decode("ascii")
    headers = {"Accept": "application/json", "Content-Type": "application/json", "Authorization": f"Basic {creds}"}
    return base_url, headers, ssl.create_default_context()


def _sumo_request(path: str, method: str = "GET", payload: dict[str, Any] | None = None) -> Any:
    base_url, headers, ctx = _get_config()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)  # nosec B310 - validated https scheme
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=60) as resp:  # nosec B310
            raw = resp.read().decode("utf-8").strip()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Sumo Logic HTTP {exc.code}: {body}") from exc


def _dispatch_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "sumo_status":
        return _sumo_request("/v1/account/contract")
    if name == "sumo_search":
        act = args["action"]
        p = args.get("params", {})
        if act == "create_job":
            body = {"query": p["query"], "from": p["from_time"], "to": p["to_time"], "timeZone": p.get("time_zone", "UTC")}
            return _sumo_request("/v1/search/jobs", method="POST", payload=body)
        jid = urllib.parse.quote(str(p["job_id"]), safe="")
        if act == "job_status":
            return _sumo_request(f"/v1/search/jobs/{jid}")
        if act == "job_records":
            return _sumo_request(f"/v1/search/jobs/{jid}/records?offset={int(p.get('offset', 0))}&limit={int(p.get('limit', 50))}")
        if act == "job_messages":
            return _sumo_request(f"/v1/search/jobs/{jid}/messages?offset={int(p.get('offset', 0))}&limit={int(p.get('limit', 50))}")
        raise ValueError(f"Unknown search action: {act}")
    if name == "sumo_admin":
        act = args["action"]
        p = args.get("params", {})
        if act == "list_collectors":
            return _sumo_request(f"/v1/collectors?limit={int(p.get('limit', 50))}")
        if act == "list_sources":
            cid = int(p["collector_id"])
            return _sumo_request(f"/v1/collectors/{cid}/sources")
        if act == "list_monitors":
            return _sumo_request("/v1/monitors/search?query=*")
        raise ValueError(f"Unknown admin action: {act}")
    raise ValueError(f"Unknown tool: {name}")


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}, "prompts": {}, "resources": {}}, "serverInfo": {"name": "sumologic-mcp", "version": "0.1.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": [{"name": "search_errors", "description": "Create a Sumo Logic search job for error logs", "arguments": []}]}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": [{"uri": "sumologic://capabilities", "name": "Sumo Logic MCP Capabilities", "mimeType": "application/json"}]}}
    if method == "resources/read":
        uri = str((req.get("params") or {}).get("uri") or "")
        if uri == "sumologic://capabilities":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps({"tools": [t["name"] for t in TOOLS]})}]}}
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource: {uri}"}}
    if method == "tools/call":
        params = req.get("params", {})
        try:
            res = _dispatch_tool(params.get("name", ""), params.get("arguments", {}))
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
        except Exception as exc:
            logger.exception("Tool failed")
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}]}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=getattr(logging, os.environ.get("LOG_LEVEL", "WARNING").upper(), logging.WARNING))
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
