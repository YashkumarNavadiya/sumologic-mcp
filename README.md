# sumologic-mcp

[![Sumologic MCP server](https://mcprush.com/badge/yashkumarnavadiya-sumo-logic-mcp/card.svg)](https://mcprush.com/to/yashkumarnavadiya-sumo-logic-mcp?ref=badge)

[![PyPI](https://img.shields.io/pypi/v/sumologic-studio-mcp.svg)](https://pypi.org/project/sumologic-studio-mcp/) [![CI](https://github.com/YashkumarNavadiya/sumologic-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/sumologic-mcp/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![MCP Registry](https://img.shields.io/badge/MCP_Registry-Published-38bdf8.svg)](https://registry.modelcontextprotocol.io/)

Token-efficient, zero-dependency Model Context Protocol (MCP) server for Sumo Logic REST API (log search jobs, collectors, sources, monitors)

## Highlights

- **Zero runtime dependencies** — pure Python standard library (`urllib`, `json`, `subprocess`, `ssl`), minimal supply-chain footprint.
- **Token-efficient output** — compact structured JSON responses designed to conserve LLM context.
- **Dual transport** — `stdio` (default for desktop clients) and `--http` (Streamable HTTP on `127.0.0.1:8000/mcp`).
- **Token-first + optional Enterprise SSO** — works immediately with static API tokens, with optional OAuth 2.1 + PKCE (`0600` local token cache).

## Quickstart & Client Configuration

### Claude Desktop / Cursor / VS Code (`uvx`)

```json
{
  "mcpServers": {
    "sumologic": {
      "command": "uvx",
      "args": [
        "sumologic-studio-mcp"
      ],
      "env": {
        "SUMO_ACCESS_KEY": "your-sumo-access-key",
        "SUMO_API_URL": "your-sumo-api-url"
      }
    }
  }
}
```

### CLI Usage (`pip` / `pipx`)

```bash
pip install sumologic-studio-mcp
sumologic-studio-mcp           # stdio (default)
sumologic-studio-mcp --http    # Streamable HTTP on 127.0.0.1:8000/mcp
```

## Tools (5)

| Tool | Description | Parameters |
|---|---|---|
| `sumo_status` | Check Sumo Logic API connectivity and account health | — |
| `sumo_search` | Log search jobs: create_job, job_status, job_records, job_messages, cancel_job | `action`*, `params` |
| `sumo_admin` | Collectors, dashboards, lookups & users: list_collectors, list_sources, list_monitors, list_dashboards, list_partitions, list_lookups, list_users | `action`*, `params` |
| `sumo_batch` | Execute multiple sumo_search or sumo_admin steps in one MCP call | `steps`* |
| `sumo_oauth` | Manage optional OAuth 2.1 + PKCE SSO authentication for sumologic-mcp (status, login, logout) | `action`*, `scope` |

*Parameters marked with `*` are required.*

## Environment Variables

| Variable | Required | Secret | Description |
|---|---|---|---|
| `SUMO_ACCESS_ID` | No | No | Configuration value for SUMO_ACCESS_ID |
| `SUMO_ACCESS_KEY` | No | Yes | Configuration value for SUMO_ACCESS_KEY |
| `SUMO_API_URL` | No | No | Configuration value for SUMO_API_URL |
| `SUMO_OAUTH_CLIENT_ID` | No | No | OAuth 2.1 + PKCE client ID for optional SSO login |
| `SUMO_OAUTH_AUTH_URL` | No | No | OAuth 2.1 authorization endpoint URL |
| `SUMO_OAUTH_TOKEN_URL` | No | No | OAuth 2.1 token endpoint URL |
| `SUMO_OAUTH_TOKEN` | No | Yes | Direct OAuth Bearer token (optional) |

## Enterprise SSO (OAuth 2.1 + PKCE) — Optional

Static API key / token auth remains the **default** — if you configure your standard API token env var, no OAuth setup is required.

For enterprise SSO (Okta, Microsoft Entra ID, Google Workspace, Ping, or native OIDC), configure:

```bash
export SUMOLOGIC_OAUTH_CLIENT_ID="your-public-client-id"
export SUMOLOGIC_OAUTH_AUTH_URL="https://sso.example.com/oauth2/authorize"
export SUMOLOGIC_OAUTH_TOKEN_URL="https://sso.example.com/oauth2/token"
export SUMOLOGIC_OAUTH_SCOPE="openid profile email"  # optional
```

Then invoke the `sumologic_oauth` tool with `{"action": "login"}` to complete browser PKCE login (tokens are cached locally with `0600` permissions and auto-refreshed), or pass a gateway-issued token via `SUMOLOGIC_OAUTH_TOKEN`.

## Security & License

- Scanned with `bandit` and tested with `pytest` on every commit via GitHub Actions CI.
- Dependabot vulnerability alerts and automated security updates enabled.
- **License:** MIT — see [LICENSE](LICENSE).

<!-- mcp-name: io.github.YashkumarNavadiya/sumologic-mcp -->
