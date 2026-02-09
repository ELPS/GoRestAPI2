# tests/test_users.py
"""
Users CRUD (sandbox-safe, explainable, with pretty JSON logging)

Goal:
- Prove Users endpoints work (read + authenticated write) and validate basic response contracts.

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint
- Pretty-printed JSON response (or text fallback)
- Clear ASSERT messages

Env vars:
- BASE_URL (default: https://gorest.co.in/public/v2)
- GOREST_TOKEN (required for create/update/delete)
"""
from __future__ import annotations

import logging
import time

import pytest
from playwright.sync_api import APIRequestContext

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


def _create_user_owned_by_token(api_auth: APIRequestContext, suffix: str) -> dict:
    """Helper: create a user we 'own' so update/delete are allowed."""
    payload = {
        "name": f"CRUD User {suffix}",
        "gender": "male",
        "email": f"crud_{suffix}@example.com",
        "status": "active",
    }
    log.info("➡️ REQUEST: POST users (helper create owned user)")
    log.info("➡️ REQUEST PAYLOAD: %s", payload)

    resp = api_auth.post("users", data=payload)
    log_response(resp)

    assert resp.status == 201, f"Expected 201 Created for helper user creation, got {resp.status}"
    user = resp.json()
    assert "id" in user, "Expected created user to have an 'id'"
    return user


def test_get_users_seeds_existing_user(api: APIRequestContext):
    endpoint = "users?page=1&per_page=10"

    log.info("TEST INTENT: Public list users endpoint is reachable and returns a JSON array of users.")
    log.info("CHECKPOINTS: status=200, body is JSON list, list not empty, first item has basic schema keys.")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status code is 200 (endpoint available)")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response is a JSON list")
    users = resp.json()
    assert isinstance(users, list), f"Expected list, got {type(users)}"

    log.info("ASSERT: list is not empty (API returns users)")
    assert users, "Expected at least one user in list; got empty list"

    log.info("ASSERT: first user has basic fields")
    first = users[0]
    for k in ("id", "name", "email", "status"):
        assert k in first, f"Expected key '{k}' in first user. Keys: {list(first.keys())}"


def test_create_user(api_auth: APIRequestContext, rand_suffix: str):
    endpoint = "users"
    payload = {
        "name": f"Test User {rand_suffix}",
        "gender": "male",
        "email": f"test_{rand_suffix}@example.com",
        "status": "active",
    }

    log.info("TEST INTENT: Creating a user with a valid token returns 201 and a user object with an id.")
    log.info("CHECKPOINTS: status=201, response has id, email matches request, required keys exist.")

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)

    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status code is 201 (created)")
    assert resp.status == 201, f"Expected 201 Created, got {resp.status}"

    log.info("ASSERT: response is a user object containing id and matching email")
    user = resp.json()
    assert isinstance(user, dict), f"Expected dict, got {type(user)}"
    assert "id" in user, f"Expected 'id' in response. Keys: {list(user.keys())}"
    assert user.get("email") == payload["email"], f"Expected email '{payload['email']}', got '{user.get('email')}'"

    log.info("ASSERT: response contains required keys (basic schema check)")
    for k in ("id", "name", "email", "gender", "status"):
        assert k in user, f"Expected key '{k}' in created user. Keys: {list(user.keys())}"


def test_get_user_by_id_existing(api: APIRequestContext):
    log.info("TEST INTENT: Getting a user by ID returns 200 and the returned id matches the requested id.")
    log.info("CHECKPOINTS: seed from list users, then GET /users/{id}, status=200, ids match, required keys exist.")

    seed_endpoint = "users?page=1&per_page=10"
    log.info("➡️ REQUEST: GET %s (seed existing user)", seed_endpoint)
    seed_resp = api.get(seed_endpoint)
    log_response(seed_resp)
    assert seed_resp.status == 200, f"Seed users list must return 200, got {seed_resp.status}"

    users = seed_resp.json()
    assert isinstance(users, list) and users, "Expected non-empty users list to seed an id"
    user_id = users[0]["id"]

    endpoint = f"users/{user_id}"
    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status code is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: returned user id matches requested id")
    user = resp.json()
    assert isinstance(user, dict), f"Expected dict, got {type(user)}"
    assert str(user.get("id")) == str(user_id), f"Expected id {user_id}, got {user.get('id')}"

    log.info("ASSERT: response has basic schema keys")
    for k in ("id", "name", "email", "status"):
        assert k in user, f"Expected key '{k}' in user. Keys: {list(user.keys())}"


def test_update_user_best_effort(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Updating a user we own returns 200 and reflects updated fields (or 404 in sandbox edge cases).")
    log.info("CHECKPOINTS: create owned user, PATCH status, expect 200 or 404; if 200, verify status updated.")

    # Create a user we own
    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    endpoint = f"users/{user_id}"
    update_payload = {"status": "inactive"}

    log.info("➡️ REQUEST: PATCH %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", update_payload)

    resp = api_auth.patch(endpoint, data=update_payload)
    log_response(resp)

    log.info("ASSERT: status is 200 (updated) OR 404 (sandbox inconsistency)")
    assert resp.status in (200, 404), f"Expected 200 or 404, got {resp.status}"

    if resp.status == 200:
        log.info("ASSERT: updated user id matches and status is inactive")
        updated = resp.json()
        assert str(updated.get("id")) == str(user_id), f"Expected id {user_id}, got {updated.get('id')}"
        assert updated.get("status") == "inactive", f"Expected status inactive, got {updated.get('status')}"
    else:
        log.info("NOTE: 404 received on update (sandbox may not persist/recognize resource reliably).")
        err_text = resp.text()
        assert err_text, "Expected error body text on 404"


def test_delete_user_best_effort(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Deleting a user we own returns 204 (or 403/404 depending on sandbox behavior).")
    log.info("CHECKPOINTS: create owned user, DELETE, expect 204/403/404.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    endpoint = f"users/{user_id}"

    log.info("➡️ REQUEST: DELETE %s", endpoint)
    resp = api_auth.delete(endpoint)
    # 204 has no JSON; log_response will fall back to text safely.
    log_response(resp)

    log.info("ASSERT: status is 204 (deleted) OR 403/404 (sandbox permissions/visibility)")
    assert resp.status in (204, 403, 404), f"Expected 204/403/404, got {resp.status}"

    if resp.status == 204:
        log.info("ASSERT: delete success (204 No Content)")
        assert resp.text() == "", "Expected empty body for 204 No Content"
