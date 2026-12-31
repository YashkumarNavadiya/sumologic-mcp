# sumologic-mcp

[![Sumo Logic MCP server](https://mcprush.com/badge/sumo-logic-mcp/card.svg)](https://mcprush.com/to/sumo-logic-mcp?ref=badge)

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
