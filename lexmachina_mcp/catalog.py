"""Shared limits and per-tool metadata published by the capabilities resource."""

from __future__ import annotations

from typing import Any

# Every result-listing tool takes one total ``limit``. No tool takes a page argument.
MIN_LIMIT = 1
DEFAULT_LIMIT = 25
MAX_LIMIT = 100

# Longest free-text value a prompt accepts for a name, case number, court or state.
MAX_PROMPT_TEXT = 200

# The caller supplies a total cap and cannot request a further page.
CAPPED_PAGING_CLASS = "PG-D"
# The server requests upstream pages itself until ``limit`` results are collected.
UPSTREAM_PAGED = "upstream-pages-collected-to-limit"
# The server makes one upstream request and trims the returned lists to ``limit``.
LOCAL_TRIM = "single-request-trimmed-to-limit"


def _limit_paging(mode: str) -> dict[str, Any]:
    return {
        "class": CAPPED_PAGING_CLASS,
        "mode": mode,
        "parameters": {
            "limit": {"default": DEFAULT_LIMIT, "minimum": MIN_LIMIT, "maximum": MAX_LIMIT},
        },
    }


TOOL_METADATA: dict[str, dict[str, Any]] = {
    "query_district_cases": {
        "group": "district_cases",
        "pagination": _limit_paging(UPSTREAM_PAGED),
    },
    "get_district_case": {"group": "district_cases", "pagination": None},
    "analyze_district_cases": {"group": "district_cases", "pagination": None},
    "find_district_cases": {"group": "district_cases", "pagination": _limit_paging(LOCAL_TRIM)},
    "query_state_cases": {"group": "state_cases", "pagination": _limit_paging(UPSTREAM_PAGED)},
    "get_state_case": {"group": "state_cases", "pagination": None},
    "query_appeals_cases": {
        "group": "appeals_cases",
        "pagination": _limit_paging(UPSTREAM_PAGED),
    },
    "get_appeals_case": {"group": "appeals_cases", "pagination": None},
    "search_law_firms": {"group": "entity_search", "pagination": _limit_paging(UPSTREAM_PAGED)},
    "search_parties": {"group": "entity_search", "pagination": _limit_paging(UPSTREAM_PAGED)},
    "search_attorneys": {"group": "entity_search", "pagination": _limit_paging(UPSTREAM_PAGED)},
    "search_judges": {"group": "entity_search", "pagination": _limit_paging(LOCAL_TRIM)},
    "list_alerts": {"group": "alerts", "pagination": _limit_paging(LOCAL_TRIM)},
    "get_alert_run_results": {"group": "alerts", "pagination": _limit_paging(LOCAL_TRIM)},
}

# Registered tools that only report that an operation is unavailable. None today.
UNAVAILABLE_TOOLS: frozenset[str] = frozenset()
