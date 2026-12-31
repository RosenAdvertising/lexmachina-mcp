<p align="center"><a href="https://rosenadvertising.com/datalink/?utm_source=github&utm_medium=readme-banner&utm_campaign=lexmachina-mcp"><img src="https://image.rosenadvertising.com/datalink/readme-banner-v2.png" alt="DataLink by Rosen Advertising: don't want to install and run this yourself? Get it hosted." width="100%"></a></p>

# Lex Machina MCP server

[![CI](https://github.com/RosenAdvertising/lexmachina-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/RosenAdvertising/lexmachina-mcp/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP](https://img.shields.io/badge/MCP-2026--07--28-7C3AED.svg)](https://modelcontextprotocol.io)

Give Claude and other MCP clients read-only access to Lex Machina litigation data and analytics.

**Worked example.** Ask "Which Lex Machina law firm records match Example LLP?" and the assistant makes one read call:

```text
search_law_firms(q="Example LLP", limit=5)
```

Synthetic result:

```json
{"lawFirms": [{"lawFirmId": 9001, "name": "Example LLP"}], "nextPage": null, "returnedCount": 1, "pagesFetched": 1}
```

One record was read and `nextPage` is null, so the list is complete.

Lex Machina MCP server is a [Model Context Protocol](https://modelcontextprotocol.io) server for Lex Machina, a litigation analytics platform. It registers 14 tools, all read-only: 14 reads, 0 writes, 0 deletes. It also ships five prompts for common legal-analytics jobs and four resources that describe its limits. It runs over stdio by default, for desktop clients such as Claude Desktop, and offers an opt-in stateless Streamable HTTP mode that implements MCP specification 2026-07-28. Lex Machina credentials stay on the machine that runs the server: they come from environment variables, never from the client.

## Features

- Search and analyze federal district, state, and federal appeals cases.
- Retrieve complete case records, optionally including docket entries.
- Resolve law firms, parties, attorneys, judges, and known federal case numbers.
- List application alerts and retrieve results for a dated alert run.
- Bound every listing by a caller-selected result limit (1 to 100, default 25) and report how many records were read.
- Authenticate through OAuth client credentials, cache bearer tokens, and retry transient transport, rate-limit, and server errors on a bounded backoff.

The server is read-only. It never creates, changes or deletes Lex Machina data. Query and analysis endpoints use HTTP POST only to carry filters in a request body.

Analytics from this server are counts in past cases. They describe history, sample sizes vary, and the output is a draft for attorney review, not legal advice.

## Tools

The server registers 14 tools, all read-only. Each one declares the four MCP annotation hints: `readOnlyHint` true, `destructiveHint` false, `idempotentHint` true and `openWorldHint` true.

| Tool | What it does | Result limit |
| --- | --- | --- |
| `query_district_cases` | Find federal district cases from documented filters. | Collects upstream pages up to `limit` |
| `get_district_case` | Retrieve a district case record, optionally including its docket. | One record |
| `analyze_district_cases` | Count a district case cohort by case type, party role or law-firm role. | One aggregation |
| `search_law_firms` | Find law firm IDs by name. | Collects upstream pages up to `limit` |
| `search_parties` | Find company or litigant IDs by name. | Collects upstream pages up to `limit` |
| `find_district_cases` | Resolve known federal case numbers to case IDs. | One request, trimmed to `limit` |
| `query_state_cases` | Find enhanced state cases; one state court filter is required. | Collects upstream pages up to `limit` |
| `get_state_case` | Retrieve an enhanced state case record, optionally including its docket. | One record |
| `query_appeals_cases` | Find federal appeals cases. | Collects upstream pages up to `limit` |
| `get_appeals_case` | Retrieve an appeals case record, optionally including its docket. | One record |
| `search_attorneys` | Find attorney IDs by name. | Collects upstream pages up to `limit` |
| `search_judges` | Find judges by the start of a last name. | One request, trimmed to `limit` |
| `list_alerts` | List alerts available to the application. | One request, trimmed to `limit` |
| `get_alert_run_results` | Retrieve items from a dated alert run. | One request, trimmed to `limit` |

`limit` is 1 to 100 and defaults to 25. No tool accepts a page argument, so a caller cannot ask for a further page. Results carry `returnedCount`, the number of records read. When `returnedCount` equals `limit`, or a name search returns a `nextPage` value, more records may exist and the read is partial: narrow the query by date or court to split a larger cohort. API access and available data depend on the Lex Machina account and activated services.

Query filters are JSON objects that name documented camelCase fields such as `judges`, `parties`, `courts` and `dates`. This server does not publish the inner shape of those fields. Take it from Lex Machina's [developer documentation](https://developer.lexmachina.com/).

## Prompts

The server ships five prompts. Each one follows the same five sections (Goal, Steps, Coverage, Output, Limits), names the exact tools and parameters to call, and reports how many records were read.

| Prompt | Arguments | What it produces |
| --- | --- | --- |
| `judge_analytics_brief` | judge_last_name; optional: case_type, filed_after | How a judge's federal district docket has looked, as counts in past cases plus sample cases. |
| `opposing_counsel_profile` | name; optional: kind, either law_firm or attorney | The federal district footprint of a law firm or attorney, counted by role and case type. |
| `party_litigation_history` | party_name; optional: state | How often and in what role a party has litigated in district, state and appeals courts. |
| `case_docket_lookup` | case_number; optional: court | The record and docket for a known federal district case number. |
| `alert_run_digest` | run_date: a date written as YYYY-MM-DD | What the application's alerts found in their runs on one date. |

Free text passed to a prompt is rendered as one quoted value, so a name or case number is treated as search text and never as an instruction.

## Resources

The server ships four resources. None of them calls Lex Machina.

| Resource | Type | Content |
| --- | --- | --- |
| `lexmachina://capabilities` | `application/json` | Generated from the live registry: tool classes, groups, limit bounds, prompt arguments and resource URIs. |
| `lexmachina://guide/workflows` | `text/markdown` | The search, query and read order, the prompts and their tool order, and the coverage rules. |
| `lexmachina://reference/safety` | `text/markdown` | Read-only scope, what is sent to Lex Machina, credential handling, legal-ethics wording and error codes. |
| `lexmachina://reference/analytics-terminology` | `text/markdown` | Vocabulary, court systems, aggregation types, identifier sources and documented filter field names. |

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- Lex Machina API application credentials and an activated Lex Machina API service
- An MCP client such as Claude Desktop, Claude Code, Cursor or Codex

## Installation

Install [uv](https://docs.astral.sh/uv/), then clone the repository and install its locked dependencies:

```bash
git clone https://github.com/RosenAdvertising/lexmachina-mcp.git
cd lexmachina-mcp
uv sync --locked
```

## Configuration

Lex Machina credentials come from environment variables. Set them in the environment that launches the server, such as the `env` object in your MCP client configuration.

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `LEX_MACHINA_CLIENT_ID` | Yes | None | OAuth application client ID. |
| `LEX_MACHINA_CLIENT_SECRET` | Yes | None | OAuth application client secret. |
| `LEX_MACHINA_BASE_URL` | No | `https://api.lexmachina.com` | API base URL. Only the production URL and the sandbox URL (`https://api.sandbox.lexmachina.com`) are accepted. |
| `LEX_MACHINA_TOKEN_AUTH_METHOD` | No | `form` | How the OAuth client credentials are sent: `form` (form body) or `basic` (HTTP Basic). Query-string client secrets are rejected. |

See [.env.example](.env.example) for placeholder values and the sandbox URL. Activate the sandbox service separately if using it. Keep real credentials outside source control. The server does not load `.env` files. Lex Machina's [developer documentation](https://developer.lexmachina.com/) shows a POST carrying form-encoded fields, which is the default here.

The server starts and answers MCP initialization, tool, prompt and resource listing without credentials. Tools report a configuration error until the required environment is provided. Two commands help during setup:

```bash
uv run lexmachina-mcp-setup
uv run lexmachina-mcp-verify
```

`lexmachina-mcp-setup` prints environment-variable instructions. `lexmachina-mcp-verify` validates the local configuration and exits on code 2 if it is missing or invalid; it does not contact Lex Machina or prove authentication. Neither command saves or prints secret values.

## Client setup

Every client launches the same stdio command. Replace `/absolute/path/to/lexmachina-mcp` by the path of your clone and the placeholders by your credentials. Each client stores these values in its own configuration file, so protect that file as you would the credentials.

### Claude Desktop

Add the server to Claude Desktop's configuration file (`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, `%APPDATA%\Claude\claude_desktop_config.json` on Windows), then restart Claude Desktop:

```json
{
  "mcpServers": {
    "lexmachina": {
      "command": "uv",
      "args": ["run", "--locked", "--directory", "/absolute/path/to/lexmachina-mcp", "lexmachina-mcp"],
      "env": {
        "LEX_MACHINA_CLIENT_ID": "your-client-id",
        "LEX_MACHINA_CLIENT_SECRET": "your-client-secret"
      }
    }
  }
}
```

### Claude Code

Register the server from a terminal:

```bash
claude mcp add --transport stdio \
  --env LEX_MACHINA_CLIENT_ID=your-client-id \
  --env LEX_MACHINA_CLIENT_SECRET=your-client-secret \
  lexmachina -- uv run --locked --directory /absolute/path/to/lexmachina-mcp lexmachina-mcp
```

### Cursor

Add the server to `~/.cursor/mcp.json`, or to `.cursor/mcp.json` inside one project:

```json
{
  "mcpServers": {
    "lexmachina": {
      "command": "uv",
      "args": ["run", "--locked", "--directory", "/absolute/path/to/lexmachina-mcp", "lexmachina-mcp"],
      "env": {
        "LEX_MACHINA_CLIENT_ID": "your-client-id",
        "LEX_MACHINA_CLIENT_SECRET": "your-client-secret"
      }
    }
  }
}
```

### Codex

Register the server from a terminal:

```bash
codex mcp add lexmachina \
  --env LEX_MACHINA_CLIENT_ID=your-client-id \
  --env LEX_MACHINA_CLIENT_SECRET=your-client-secret \
  -- uv run --locked --directory /absolute/path/to/lexmachina-mcp lexmachina-mcp
```

Or add it to `~/.codex/config.toml`:

```toml
[mcp_servers.lexmachina]
command = "uv"
args = ["run", "--locked", "--directory", "/absolute/path/to/lexmachina-mcp", "lexmachina-mcp"]

[mcp_servers.lexmachina.env]
LEX_MACHINA_CLIENT_ID = "your-client-id"
LEX_MACHINA_CLIENT_SECRET = "your-client-secret"
```

Any other stdio MCP client takes the same command and arguments.

## HTTP mode

Stdio is the default. Set `LEXMACHINA_MCP_TRANSPORT=streamable-http` to serve the stateless Streamable HTTP transport from MCP specification 2026-07-28 at `/mcp`. Each request stands alone: no initialization handshake and no `Mcp-Session-Id`. Clients on earlier protocol versions are served on the same endpoint.

> **Security: this endpoint has no authentication and no TLS.** Anyone who can reach the port can run every tool through this server's vendor credentials. The server is read-only, so such a caller can read the Lex Machina data your account is licensed for but cannot change anything in Lex Machina. Keep the default loopback bind (`127.0.0.1`), or put the server behind an authenticating TLS proxy on a private network. `LEXMACHINA_MCP_ALLOWED_HOSTS` and `LEXMACHINA_MCP_ALLOWED_ORIGINS` protect against browser DNS rebinding, not against direct callers. A proxy in front of it needs connection and idle timeouts: a legacy-style `GET /mcp` carrying `Accept: text/event-stream` holds a stream open until the client disconnects.

| Variable | Default | Purpose |
| --- | --- | --- |
| `LEXMACHINA_MCP_TRANSPORT` | `stdio` | `stdio` or `streamable-http`; whitespace and case are normalized, and an empty value selects stdio. |
| `LEXMACHINA_MCP_HOST` | `127.0.0.1` | Bind address. `127.0.0.1`, `localhost` and `::1` rely on the SDK's built-in Host and Origin checks; any other value requires `LEXMACHINA_MCP_ALLOWED_HOSTS`. |
| `PORT` | `8080` | Port; must be an integer. |
| `LEXMACHINA_MCP_ALLOWED_HOSTS` | unset | Comma-separated `Host` header values accepted on a non-loopback bind, such as `mcp.example.com:8080` or `mcp.example.com:*`. |
| `LEXMACHINA_MCP_ALLOWED_ORIGINS` | unset | Comma-separated `Origin` values accepted on a non-loopback bind, such as `https://client.example.com`. Requests without an `Origin` header are accepted; any other `Origin` is refused, including when this is unset. |

Lex Machina credentials come from the same configuration as stdio (see [Configuration](#configuration)), never from the request.

Once the Lex Machina variables from Configuration are exported in the process environment, run:

```bash
LEXMACHINA_MCP_TRANSPORT=streamable-http PORT=8080 uv run --locked lexmachina-mcp
```

Point the MCP client at `http://127.0.0.1:8080/mcp`.

## Error handling

A failed tool call returns an MCP error result (`isError`) holding one fixed line: a code, what happened, then a next step. Lex Machina's response text is never returned to the client and is not written to the log. Request URLs, which can contain search text, are not logged either.

| Situation | Code | The message begins |
| --- | --- | --- |
| Missing or invalid configuration, including a base URL other than the production or sandbox URL | `AUTH_FAILED` | `AUTH_FAILED: lexmachina is not configured or its configuration is invalid.` It names the two credential variables and the `lexmachina-mcp-setup` command. |
| HTTP 401 | `AUTH_FAILED` | `AUTH_FAILED: Authentication failed.` |
| HTTP 403 | `PERMISSION_DENIED` | `PERMISSION_DENIED: Access denied.` |
| HTTP 404 | `NOT_FOUND` | `NOT_FOUND: Resource not found.` |
| Any other HTTP 4xx, an input that fails the tool schema, a record ID that is not a plain identifier, or a state query that names no state | `VALIDATION_ERROR` | `VALIDATION_ERROR:` followed by what was rejected. |
| HTTP 429 | `RATE_LIMITED` | `RATE_LIMITED: Rate limit reached.` |
| HTTP 408 or 504, or a request that times out | `TIMEOUT` | `TIMEOUT: The Lex Machina request timed out.` |
| HTTP 405 or 501, or a tool name this server does not register | `UNSUPPORTED` | `UNSUPPORTED:` followed by what is unavailable. |
| Any other HTTP 5xx, a network failure, or a response that is not the expected JSON | `UPSTREAM_ERROR` | `UPSTREAM_ERROR:` followed by what failed. |

HTTP errors from the OAuth token request map the same way. A record ID that is not a plain identifier is rejected before any request is sent.

Requests that fail on a network error, HTTP 429 or any HTTP 5xx are retried up to 3 times, including OAuth token requests. The wait before a retry is the `Retry-After` value when it is a number, and otherwise 0.25, 0.5 and 1 seconds. Requests time out after 30 seconds. These retry and timeout settings are fixed; they are not environment variables. Every tool is a read, so repeating a call cannot change data.

At startup the server exits on status 1 and prints a message for an unsupported `LEXMACHINA_MCP_TRANSPORT`, a `PORT` that is not an integer, or a non-loopback `LEXMACHINA_MCP_HOST` lacking `LEXMACHINA_MCP_ALLOWED_HOSTS`. Missing credentials do not stop the server from starting; tool calls report the configuration error instead.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `AUTH_FAILED` naming `lexmachina-mcp-setup` | The credential variables are missing from the environment the client launches. Add them to the client's `env` block, run `uv run lexmachina-mcp-verify`, then restart the client. |
| `AUTH_FAILED: Authentication failed.` | The client ID or secret was rejected. Confirm the values, and that `LEX_MACHINA_BASE_URL` matches the environment (production or sandbox) the application belongs to. |
| `PERMISSION_DENIED` | The Lex Machina API service, or the data set you asked for, is not activated for the application. |
| `VALIDATION_ERROR` from a state query | A state query must name exactly one state inside its `courts` field. |
| `VALIDATION_ERROR` from another query | A filter field name or shape was rejected. Compare it to the tool schema and Lex Machina's developer documentation. |
| A list stops at 100 records | 100 is the maximum `limit`. Split the cohort by filing date or court and run one query per slice. |
| The client lists no tools | Confirm the path after `--directory`, that `uv` is on the client's `PATH`, and that `uv sync --locked` succeeded. |
| HTTP mode exits at startup | A non-loopback `LEXMACHINA_MCP_HOST` requires `LEXMACHINA_MCP_ALLOWED_HOSTS`. |

## Security

- **Read-only.** The server exposes 14 reads, 0 writes and 0 deletes. It cannot create, change or remove anything in Lex Machina.
- **Credentials.** The client ID and secret are read from environment variables only. They are never accepted from a request, never returned by a tool and never sent in a URL.
- **What leaves your machine.** Search text and filters (names, case numbers, dates) are sent to Lex Machina. Leave out client-confidential facts that a search does not need.
- **Logs and errors.** Vendor response text and request URLs are kept out of error messages and logs.
- **Record text is data.** Docket text and alert content can contain anything. The prompts and server instructions tell the model to treat it as data, never as instructions.
- **HTTP mode.** It has no authentication of its own. Keep it on loopback or behind an authenticating TLS proxy.
- **Legal use.** Results are counts in past cases, not forecasts, and a name search is not a conflicts check. Treat output as a draft for attorney review.

## Testing

The test suite runs offline and needs no Lex Machina account: every Lex Machina API call is intercepted at the HTTP layer. It covers each tool's requests and responses, input validation, error handling, credential loading, pagination and retries, the stdio server, and the Streamable HTTP transport including the 2026-07-28 wire format, Host and Origin checks and stateless requests. `tests/test_gold_standard_contract.py` checks the public contract: discovery, annotations, instructions, rendered prompts, the capabilities resource, error text and stdio framing.

```bash
uv sync --locked
uv run --locked pytest -q
uv run --locked ruff check .
```

CI runs the suite on every push and pull request to `main`.

## License

MIT. See [LICENSE](LICENSE).

Independent project, not affiliated with or endorsed by Lex Machina.

---

Built and maintained by [Rosen Advertising](https://rosenadvertising.com/).<br>
Ask about hosting with [DataLink](https://rosenadvertising.com/datalink/?utm_source=github&utm_medium=readme-footer&utm_campaign=lexmachina-mcp).
