"""
Health & Basics tests

Goal:
- Prove the GoREST API is reachable and returning correct basic structures.
- These tests are smoke checks: fast, non-destructive, and high-signal.

What you'll see in console:
- Intent (what we're testing)
- Request + response (already implemented)
- Checkpoints (what each assertion validates)
"""

from __future__ import annotations

import logging

import pytest
from playwright.sync_api import APIRequestContext

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


@pytest.mark.smoke
def test_health_list_users(api: APIRequestContext):
    endpoint = "users"

    log.info("TEST INTENT: Users list endpoint is reachable and returns a non-empty JSON array.")
    log.info("CHECKPOINTS: status=200, body is JSON list, list not empty, first item has expected keys.")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status code is 200 (endpoint available)")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response body parses as JSON list (contract: array response)")
    data = resp.json()
    assert isinstance(data, list), f"Expected list JSON response, got {type(data)}"

    log.info("ASSERT: list is not empty (API returns data)")
    assert len(data) > 0, "Expected at least one user, got empty list"

    log.info("ASSERT: first user contains required fields (basic schema check)")
    first = data[0]
    for k in ("id", "name", "email", "status"):
        assert k in first, f"Expected key '{k}' in first user. Keys: {list(first.keys())}"


@pytest.mark.smoke
def test_health_list_posts(api: APIRequestContext):
    endpoint = "posts?page=1&per_page=5"

    log.info("TEST INTENT: Posts list endpoint is reachable and returns a JSON array.")
    log.info("CHECKPOINTS: status=200, body is JSON list (can be empty).")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status code is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response body parses as JSON list")
    data = resp.json()
    assert isinstance(data, list), f"Expected list JSON response, got {type(data)}"
    # note: posts list may be empty; this is valid


@pytest.mark.smoke
def test_health_list_todos(api: APIRequestContext):
    endpoint = "todos?page=1&per_page=5"

    log.info("TEST INTENT: Todos list endpoint is reachable and returns a JSON array.")
    log.info("CHECKPOINTS: status=200, body is JSON list (can be empty).")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status code is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response body parses as JSON list")
    data = resp.json()
    assert isinstance(data, list), f"Expected list JSON response, got {type(data)}"
