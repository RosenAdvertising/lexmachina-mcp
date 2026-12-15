"""Lazy client creation and a safe boundary for MCP tool failures."""

from __future__ import annotations

from typing import Any

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError

from lexmachina_mcp.client import LexMachinaAPIError, LexMachinaClient
from lexmachina_mcp.config import Config, ConfigurationError
from lexmachina_mcp.paths import validate_path_arguments

CONFIGURATION_HELP = (
    "lexmachina is not configured or its configuration is invalid. "
    "Set LEX_MACHINA_CLIENT_ID, LEX_MACHINA_CLIENT_SECRET. "
    "LEX_MACHINA_TOKEN_AUTH_METHOD must be form or basic; query mode is rejected. "
    "Run lexmachina-mcp-setup for instructions, then restart the MCP server."
)


class LazyClient:
    """Create a client only on tool use, never during initialize or tools/list."""

    def __init__(self) -> None:
        self._client: LexMachinaClient | None = None

    def __getattr__(self, name: str) -> Any:
        if self._client is None:
            self._client = LexMachinaClient(Config.from_env())
        return getattr(self._client, name)

    async def __aenter__(self) -> LazyClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._client is not None:
            close = getattr(self._client, "aclose", None)
            if close is not None:
                await close()
            self._client = None


ERROR_CODES = (
    "AUTH_FAILED",
    "PERMISSION_DENIED",
    "NOT_FOUND",
    "VALIDATION_ERROR",
    "RATE_LIMITED",
    "UPSTREAM_ERROR",
    "TIMEOUT",
    "UNSUPPORTED",
)
_CODE_PREFIXES = tuple(f"{code}: " for code in ERROR_CODES)


def coded_error(code: str, explanation: str, next_step: str) -> ToolError:
    """Build the one-line public form: a code, what happened, then what to do next."""
    return ToolError(f"{code}: {explanation} {next_step}")


def _status_error(status: object) -> ToolError:
    if status == 401:
        return coded_error(
            "AUTH_FAILED",
            "Authentication failed.",
            "Check credentials with lexmachina-mcp-setup.",
        )
    if status == 403:
        return coded_error(
            "PERMISSION_DENIED",
            "Access denied.",
            "Check account permissions and the Lex Machina services activated for this "
            "application.",
        )
    if status == 404:
        return coded_error(
            "NOT_FOUND",
            "Resource not found.",
            "Check the record ID and account access.",
        )
    if status == 429:
        return coded_error(
            "RATE_LIMITED",
            "Rate limit reached.",
            "Wait before retrying the read.",
        )
    if status in (408, 504):
        return coded_error(
            "TIMEOUT",
            "The Lex Machina request timed out.",
            "Wait, then retry the read or narrow the query.",
        )
    if status in (405, 501):
        return coded_error(
            "UNSUPPORTED",
            "Lex Machina does not offer this operation to this application.",
            "Check the tool inputs and the services activated for the account.",
        )
    if isinstance(status, int) and 500 <= status <= 599:
        return coded_error(
            "UPSTREAM_ERROR",
            "Lex Machina service unavailable.",
            "Wait, then retry the read.",
        )
    if isinstance(status, int) and 400 <= status <= 499:
        return coded_error(
            "VALIDATION_ERROR",
            "Lex Machina rejected the request.",
            "Check the inputs and filter field names against the tool schema.",
        )
    return coded_error(
        "UPSTREAM_ERROR",
        "Lex Machina returned a response that could not be used.",
        "Check the inputs and API configuration, then retry the read.",
    )


def safe_error(exc: Exception) -> ToolError:
    """Map error types/status codes; never interpolate exception or vendor text."""
    if isinstance(exc, ConfigurationError):
        return ToolError(f"AUTH_FAILED: {CONFIGURATION_HELP}")
    if isinstance(exc, LexMachinaAPIError):
        return _status_error(exc.status_code)
    if isinstance(exc, httpx.TimeoutException):
        return coded_error(
            "TIMEOUT",
            "The Lex Machina request timed out.",
            "Check connectivity, then retry the read or narrow the query.",
        )
    if isinstance(exc, httpx.RequestError):
        return coded_error(
            "UPSTREAM_ERROR",
            "Connection to Lex Machina failed.",
            "Check connectivity, then retry the read.",
        )
    if type(exc) is ToolError:
        text = str(exc)
        if text.startswith(_CODE_PREFIXES):
            return exc
        if text.startswith("Unknown tool"):
            return coded_error(
                "UNSUPPORTED",
                "Unknown tool.",
                "Check the tool name against the tools this server lists.",
            )
        return coded_error(
            "VALIDATION_ERROR",
            "The tool call was rejected.",
            "Check the tool name and inputs against the tool schema.",
        )
    if isinstance(exc, ValueError):
        return coded_error(
            "VALIDATION_ERROR",
            "Invalid tool input or response.",
            "Check the tool schema and supplied values.",
        )
    return coded_error(
        "UPSTREAM_ERROR",
        "The operation could not be completed.",
        "Check configuration and service availability, then retry the read.",
    )


class SafeMCPServer(MCPServer):
    """Translate failures before the SDK logs or returns their private details."""

    async def call_tool(
        self, name: str, arguments: dict[str, Any] | None = None, context: Any = None
    ) -> Any:
        # Omitted arguments mean "no inputs": defaults apply and the SDK reports any
        # required input that is missing.
        arguments = {} if arguments is None else arguments
        try:
            if not isinstance(arguments, dict):
                raise coded_error(
                    "VALIDATION_ERROR",
                    "Tool arguments must be one JSON object.",
                    "Check the inputs against the tool schema.",
                )
            validate_path_arguments(name, arguments)
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError as exc:
            raise safe_error(exc.__cause__ or exc) from None
        except ToolError as exc:
            # The SDK wraps deliberate ToolErrors; classify the original typed failure.
            raise safe_error(exc.__cause__ or exc) from None
        except Exception as exc:
            raise safe_error(exc) from None
