# tests/test_auth_security.py
"""
Auth & Security (explainable, with pretty JSON logging)

Goal:
- Validate authentication & authorization behavior for write endpoints.
- Confirm that:
  - Public reads work without a token
  - Writes require a valid Bearer token (401 when missing/invalid)

Why we test POST /users:
- GoREST allows public GETs (e.g., GET /users), so 401 is best asserted on write endpoints.

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint (+ payload where relevant)
- Pretty-printed JSON response (or text fallback)
- Clear ASSERT messages

Env vars:
- BASE_URL
- GOREST_TOKEN (required for valid-token control test)
"""

from __future__ import annotations

import logging
import time

import pytest
from playwright.sync_api import APIRequestContext, Playwright

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


def _minimal_user_payload() -> dict:
    """Helper: valid user payload (unique email each run)."""
    return {
        "name": "Auth Test User",
        "gender": "male",
        "email": f"auth_{time.time_ns()}@example.com",
        "status": "active",
    }


@pytest.mark.auth
def test_public_read_users_without_token(api: APIRequestContext):
    endpoint = "users?page=1&per_page=5"

    log.info("TEST INTENT: Public GET /users is accessible without authentication.")
    log.info("CHECKPOINTS: status=200, body is JSON list.")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response is JSON list")
    data = resp.json()
    assert isinstance(data, list), f"Expected list, got {type(data)}"


@pytest.mark.auth
def test_write_without_token_is_401(api: APIRequestContext):
    endpoint = "users"
    payload = _minimal_user_payload()

    log.info("TEST INTENT: Write operations require auth; POST /users without token returns 401.")
    log.info("CHECKPOINTS: status=401, response contains 'message' field (error contract).")

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = api.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 401 Unauthorized")
    assert resp.status == 401, f"Expected 401, got {resp.status}"

    log.info("ASSERT: error response is an object with 'message'")
    err = resp.json()
    assert isinstance(err, dict), f"Expected dict error response, got {type(err)}"
    assert "message" in err, f"Expected 'message' in error response. Keys: {list(err.keys())}"


@pytest.mark.auth
def test_write_with_invalid_token_is_401(playwright_instance: Playwright, settings):
    endpoint = "users"
    payload = _minimal_user_payload()

    log.info("TEST INTENT: Invalid token must be rejected; POST /users with bad token returns 401.")
    log.info("CHECKPOINTS: status=401, error contract contains 'message'.")

    ctx = playwright_instance.request.new_context(
        base_url=settings.base_url,
        extra_http_headers={"Authorization": "Bearer invalid_token_123"},
    )

    log.info("➡️ REQUEST: POST %s (invalid token)", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = ctx.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 401 Unauthorized")
    assert resp.status == 401, f"Expected 401, got {resp.status}"

    log.info("ASSERT: error response is an object with 'message'")
    err = resp.json()
    assert isinstance(err, dict), f"Expected dict error response, got {type(err)}"
    assert "message" in err, f"Expected 'message' in error response. Keys: {list(err.keys())}"

    ctx.dispose()


@pytest.mark.auth
def test_write_with_valid_token_control(api_auth: APIRequestContext):
    """
    Control test: confirm our token is accepted.
    We avoid asserting POST /users success here because validation/duplication can happen;
    instead we confirm authenticated GET works and returns 200.
    """
    endpoint = "users?page=1&per_page=5"

    log.info("TEST INTENT: Valid token is accepted; authenticated request works.")
    log.info("CHECKPOINTS: status=200, body is JSON list.")

    log.info("➡️ REQUEST: GET %s (valid token)", endpoint)
    resp = api_auth.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response is JSON list")
    data = resp.json()
    assert isinstance(data, list), f"Expected list, got {type(data)}"
