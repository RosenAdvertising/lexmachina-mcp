"""Shared offline test fixtures."""

from __future__ import annotations

import copy
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

import httpx
import pytest
from mcp import Client

from lexmachina_mcp import server
from lexmachina_mcp.catalog import TOOL_METADATA
from lexmachina_mcp.client import LexMachinaClient
from lexmachina_mcp.config import SANDBOX_BASE_URL, Config


@pytest.fixture
def config() -> Config:
    """Return non-secret test configuration for the sandbox hostname."""

    return Config(
        client_id="test-client-id",
        client_secret="test-client-secret",
        base_url="https://api.sandbox.lexmachina.com",
        backoff_base_seconds=0.001,
    )


TOKEN_PATH = "/oauth2/token"

# Synthetic responses, one per endpoint family. No value comes from a real account.
SYNTHETIC_RESPONSES: dict[str, dict[str, Any]] = {
    "/query-district-cases": {"cases": [{"districtCaseId": 101, "url": "/district-cases/101"}]},
    "/query-state-cases": {"cases": [{"stateCaseId": 201, "url": "/state-cases/201"}]},
    "/query-appeals-cases": {"cases": [{"appealsCaseId": 301, "url": "/appeals-cases/301"}]},
    "/analyze-district-cases/from-query": {
        "totalCases": 1,
        "aggregation": [{"caseType": "Patent", "count": 1}],
    },
    "/search-law-firms": {"totalCount": 1, "page": 1, "nextPage": None, "lawFirms": [{"id": 1}]},
    "/search-parties": {"totalCount": 1, "page": 1, "nextPage": None, "parties": [{"id": 2}]},
    "/search-attorneys": {"totalCount": 1, "page": 1, "nextPage": None, "attorneys": [{"id": 4}]},
    "/search-judges": {"federalJudges": [{"federalJudgeId": 5}], "stateJudges": []},
    "/find-district-cases": {"matches": [{"districtCaseId": 101}]},
    "/district-cases/101": {"districtCaseId": 101, "title": "Example v. Sample"},
    "/state-cases/201": {"stateCaseId": 201, "title": "Example State Matter"},
    "/appeals-cases/301": {"appealsCaseId": 301, "title": "Example Appeal"},
    "/alerts": {"alerts": [{"alertId": 6, "customName": "New matters"}]},
    "/alerts/runs/6/2026-08-01": {"alertId": 6, "count": 1, "items": [{"districtCaseId": 101}]},
}

TOOL_SAMPLES: dict[str, dict[str, Any]] = {
    "query_district_cases": {"query": {"caseStatus": "Open"}, "limit": 2},
    "get_district_case": {"district_case_id": 101, "include_docket": True},
    "analyze_district_cases": {
        "analytic_type": "CaseCountByType",
        "district_case_query": {"caseStatus": "Open"},
    },
    "search_law_firms": {"q": "Example", "limit": 2},
    "search_parties": {"q": "Example", "limit": 2},
    "find_district_cases": {"case_numbers": ["1:24-cv-00001"], "court": "D.N.J.", "limit": 2},
    "query_state_cases": {"query": {"courts": {"state": "CA"}}, "limit": 2},
    "get_state_case": {"state_case_id": 201},
    "query_appeals_cases": {"query": {"caseStatus": "Open"}, "limit": 2},
    "get_appeals_case": {"appeals_case_id": 301},
    "search_attorneys": {"q": "Sample", "limit": 2},
    "search_judges": {"q": "Sam", "limit": 2},
    "list_alerts": {"limit": 2},
    "get_alert_run_results": {"alert_id": 6, "date": "2026-08-01", "limit": 2},
}

PROMPT_SAMPLES: dict[str, dict[str, str]] = {
    "judge_analytics_brief": {
        "judge_last_name": "Sample",
        "case_type": "Patent",
        "filed_after": "2024-01-01",
    },
    "opposing_counsel_profile": {"name": "Example & Sample LLP", "kind": "attorney"},
    "party_litigation_history": {"party_name": "Example Holdings, Inc.", "state": "CA"},
    "case_docket_lookup": {"case_number": "1:24-cv-00001", "court": "D.N.J."},
    "alert_run_digest": {"run_date": "2026-12-14"},
}

# One simulated vendor failure per public error code.
SIMULATED_FAILURES: dict[str, int | str] = {
    "AUTH_FAILED": 401,
    "PERMISSION_DENIED": 403,
    "NOT_FOUND": 404,
    "VALIDATION_ERROR": 422,
    "RATE_LIMITED": 429,
    "UPSTREAM_ERROR": 503,
    "TIMEOUT": "timeout",
    "UNSUPPORTED": 501,
}


class MockVendor:
    """Answer Lex Machina requests in memory and record anything that is not a read."""

    def __init__(self, read_posts: set[str]) -> None:
        self.read_posts = set(read_posts)
        self.requests: list[tuple[str, str]] = []
        self.token_requests = 0
        self.mutations: list[tuple[str, str]] = []
        self.failure: tuple[int | str, str] | None = None

    def handle(self, request: httpx.Request) -> httpx.Response:
        method, path = request.method, request.url.path
        if path == TOKEN_PATH:
            # Authentication only: the token exchange carries no business data. It is
            # counted so a test can assert that a rejected call sent nothing at all.
            self.token_requests += 1
            return httpx.Response(200, json={"access_token": "synthetic", "expires_in": 3600})
        self.requests.append((method, path))
        if method != "GET" and path not in self.read_posts:
            self.mutations.append((method, path))
        if self.failure is not None:
            status, marker = self.failure
            if status == "timeout":
                raise httpx.ReadTimeout(marker, request=request)
            return httpx.Response(
                int(status),
                json={"detail": marker, "message": marker},
                headers={"X-Vendor-Detail": marker},
            )
        return httpx.Response(200, json=SYNTHETIC_RESPONSES[path])


class GoldApp:
    """What the shared contract test needs from one offline server instance."""

    stdio = "lexmachina_mcp.server:run"
    stdio_env: dict[str, str] = {}

    def __init__(self, client: Client, vendor: MockVendor) -> None:
        self.server = server.mcp
        self.client = client
        self.vendor = vendor
        self.mutations = vendor.mutations
        self.tool_samples = copy.deepcopy(TOOL_SAMPLES)
        self.prompt_samples = copy.deepcopy(PROMPT_SAMPLES)
        # Paging classes and bounds come from the server constants, not from the served JSON.
        self.metadata = copy.deepcopy(TOOL_METADATA)

    async def error_probe(self, code: str, marker: str) -> str:
        """Fail one real tool call at the vendor and return the public error text."""
        self.vendor.failure = (SIMULATED_FAILURES[code], marker)
        try:
            result = await self.client.call_tool("get_district_case", {"district_case_id": 101})
        finally:
            self.vendor.failure = None
        assert result.is_error
        return result.content[0].text


@asynccontextmanager
async def _gold_factory(contract: dict[str, Any]) -> AsyncIterator[GoldApp]:
    vendor = MockVendor(contract["READ_POST_ALLOWLIST"])
    http = httpx.AsyncClient(transport=httpx.MockTransport(vendor.handle))
    api = LexMachinaClient(
        Config(
            client_id="synthetic-client-id",
            client_secret="synthetic-client-secret",
            base_url=SANDBOX_BASE_URL,
            backoff_base_seconds=0.0,
        ),
        http_client=http,
    )
    server.configure_client(api)
    try:
        async with Client(server.mcp) as client:
            yield GoldApp(client, vendor)
    finally:
        server.configure_client(None)
        await http.aclose()


@pytest.fixture
def gold_adapter() -> Callable[[dict[str, Any]], AbstractAsyncContextManager[GoldApp]]:
    """Return the offline adapter factory used by the shared contract test."""

    return _gold_factory
