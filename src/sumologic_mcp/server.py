from __future__ import annotations

import base64
import argparse
import json
import logging
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from sumologic_mcp.http_transport import serve_http

from sumologic_mcp.oauth_pkce import TokenStore, is_token_expired, login_with_pkce, refresh_access_token

logger = logging.getLogger("sumologic_mcp")


TOOLS: list[dict[str, Any]] = [
    {
        "name": "sumo_status",
        "description": "Check Sumo Logic API connectivity and account health",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "sumo_search",
        "description": "Log search jobs: create_job, job_status, job_records, job_messages, cancel_job",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "create_job",
                        "job_status",
                        "job_records",
                        "job_messages",
                        "cancel_job"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "sumo_admin",
        "description": "Collectors, dashboards, lookups & users: list_collectors, list_sources, list_monitors, list_dashboards, list_partitions, list_lookups, list_users",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "list_collectors",
                        "list_sources",
                        "list_monitors",
                        "list_dashboards",
                        "list_partitions",
                        "list_lookups",
                        "list_users"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "sumo_batch",
        "description": "Execute multiple sumo_search or sumo_admin steps in one MCP call",
        "inputSchema": {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                }
            },
            "required": [
                "steps"
            ]
        }
    },
    {
        "name": "sumo_oauth",
        "description": "Manage optional OAuth 2.1 + PKCE SSO authentication for sumologic-mcp (status, login, logout)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "status",
                        "login",
                        "logout"
                    ],
                    "description": "OAuth action to perform"
                },
                "scope": {
                    "type": "string",
                    "description": "Optional OAuth scopes (defaults to openid profile email)"
                }
            },
            "required": [
                "action"
            ]
        }
    }
]

def _oauth_token_store() -> TokenStore:
    custom = os.environ.get("SUMO_OAUTH_TOKEN_FILE", "").strip()
    path = Path(custom).expanduser() if custom else Path.home() / ".config" / "sumologic-mcp" / "oauth_token.json"
    return TokenStore(path)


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
        if act == "cancel_job":
            return _sumo_request(f"/v1/search/jobs/{jid}", method="DELETE")
        raise ValueError(f"Unknown search action: {act}")
    if name == "sumo_admin":
        act = args["action"]
        p = args.get("params", {})
        limit = int(p.get("limit", 50))
        if act == "list_collectors":
            return _sumo_request(f"/v1/collectors?limit={limit}")
        if act == "list_sources":
            cid = int(p["collector_id"])
            return _sumo_request(f"/v1/collectors/{cid}/sources")
        if act == "list_monitors":
            return _sumo_request("/v1/monitors/search?query=*")
        if act == "list_dashboards":
            return _sumo_request(f"/v2/dashboards?limit={limit}")
        if act == "list_partitions":
            return _sumo_request(f"/v1/partitions?limit={limit}")
        if act == "list_lookups":
            return _sumo_request(f"/v1/lookupTables?limit={limit}")
        if act == "list_users":
            return _sumo_request(f"/v1/users?limit={limit}")
        raise ValueError(f"Unknown admin action: {act}")
    if name == "sumo_oauth":
        act = args["action"]
        store = _oauth_token_store()
        if act == "status":
            tok = store.load()
            return {
                "has_cached_token": bool(tok and tok.get("access_token")),
                "expired": is_token_expired(tok) if tok else True,
                "oauth_configured": bool(os.environ.get("SUMO_OAUTH_CLIENT_ID") and os.environ.get("SUMO_OAUTH_AUTH_URL") and os.environ.get("SUMO_OAUTH_TOKEN_URL")),
                "token_file": str(store.path),
            }
        if act == "logout":
            store.clear()
            return {"logged_out": True}
        if act == "login":
            cid = os.environ.get("SUMO_OAUTH_CLIENT_ID", "").strip()
            aurl = os.environ.get("SUMO_OAUTH_AUTH_URL", "").strip()
            turl = os.environ.get("SUMO_OAUTH_TOKEN_URL", "").strip()
            if not (cid and aurl and turl):
                raise RuntimeError("Set SUMO_OAUTH_CLIENT_ID, SUMO_OAUTH_AUTH_URL, and SUMO_OAUTH_TOKEN_URL")
            scope = str(args.get("scope") or os.environ.get("SUMO_OAUTH_SCOPE") or "openid profile email")
            tok = login_with_pkce(auth_url=aurl, token_url=turl, client_id=cid, scope=scope, store=store)
            return {"logged_in": True, "has_refresh_token": bool(tok.get("refresh_token")), "expires_in": tok.get("expires_in")}
        raise ValueError(f"Unknown oauth action: {act}")

    if name == "sumo_batch":
        results = []
        for idx, step in enumerate(args.get("steps", [])):
            tname = step.get("tool", "")
            if tname == "sumo_batch":
                raise ValueError("Nested sumo_batch not allowed")
            results.append({"step": idx, "tool": tname, "result": _dispatch_tool(tname, step.get("args", {}))})
        return {"completed": len(results), "results": results}
    raise ValueError(f"Unknown tool: {name}")


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}, "prompts": {}, "resources": {}}, "serverInfo": {"name": "sumologic-mcp", "version": "0.2.0"}}}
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
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--http", action="store_true", help="Run Streamable HTTP transport instead of stdio")
    parser.add_argument("--host", default=os.environ.get("MCP_HTTP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MCP_HTTP_PORT", "8000")))
    args, _ = parser.parse_known_args()
    if args.http or os.environ.get("MCP_TRANSPORT", "").strip().lower() == "http":
        serve_http(server_name="sumologic-mcp", tools_count=len(TOOLS), rpc_handler=handle_rpc_request, host=args.host, port=args.port)
        return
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
