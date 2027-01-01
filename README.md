# sumologic-mcp

[![Sumo Logic MCP server](https://mcprush.com/badge/yashkumarnavadiya-sumo-logic-mcp/card.svg)](https://mcprush.com/to/yashkumarnavadiya-sumo-logic-mcp?ref=badge)

[![CI](https://github.com/YashkumarNavadiya/sumologic-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/sumologic-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Token-efficient, zero-dependency **MCP server for Sumo Logic** — run log search jobs, inspect collectors/sources, and query monitors via the Sumo Logic REST API.

## Installation
```json
{
  "mcpServers": {
    "sumologic": {
      "command": "uvx",
      "args": ["sumologic-studio-mcp"],
      "env": {
        "SUMO_API_URL": "https://api.sumologic.com/api",
        "SUMO_ACCESS_ID": "your-access-id",
        "SUMO_ACCESS_KEY": "your-access-key"
      }
    }
  }
}
```

## License
MIT — see [LICENSE](LICENSE).

---

*Independent community MCP server; not affiliated with Sumo Logic Inc.*

<!-- mcp-name: io.github.YashkumarNavadiya/sumologic-mcp -->

## Enterprise SSO (OAuth 2.1 + PKCE) — Optional

Static API key / token auth remains the **default** — if you already set your standard API token env var, no OAuth setup is required.

For enterprise SSO (Okta, Microsoft Entra ID, Google Workspace, Ping, or native OIDC), configure:

```bash
export SUMO_OAUTH_CLIENT_ID="your-public-client-id"
export SUMO_OAUTH_AUTH_URL="https://sso.example.com/oauth2/authorize"
export SUMO_OAUTH_TOKEN_URL="https://sso.example.com/oauth2/token"
export SUMO_OAUTH_SCOPE="openid profile email"  # optional
```

Then run the `sumo_oauth` tool with `{"action": "login"}` to complete browser PKCE login (tokens are stored locally with `0600` permissions and auto-refreshed), or pass a gateway-issued token directly via `SUMO_OAUTH_TOKEN`.
