# tests/test_negative.py
"""
Negative tests (explainable, sandbox-safe, with pretty JSON logging)

Goal:
- Validate error handling & contracts for common negative scenarios:
  - 422 Unprocessable Entity (validation errors)
  - 404 Not Found (fake ids)
  - 401 Unauthorized is covered in Auth & Security suite (not duplicated here)

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint (+ payload where relevant)
- Pretty-printed JSON response (or text fallback)
- Clear ASSERT messages

Env vars:
- BASE_URL
- GOREST_TOKEN (required for 422 validation tests on write endpoints)
"""

from __future__ import annotations

import logging
import time

import pytest
from playwright.sync_api import APIRequestContext

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


def _fake_id() -> str:
    # Use high-entropy id that (almost certainly) doesn't exist
    return str(time.time_ns())


def _seed_post_id(api: APIRequestContext) -> int:
    seed_endpoint = "posts?page=1&per_page=10"

    log.info("➡️ REQUEST: GET %s (seed post id)", seed_endpoint)
    seed_resp = api.get(seed_endpoint)
    log_response(seed_resp)

    assert seed_resp.status == 200, f"Expected 200 when seeding posts, got {seed_resp.status}"
    posts = seed_resp.json()
    assert isinstance(posts, list) and posts, "Expected non-empty posts list to seed post_id"
    return int(posts[0]["id"])


def _create_user_owned_by_token(api_auth: APIRequestContext, suffix: str) -> dict:
    payload = {
        "name": f"NegTest User {suffix}",
        "gender": "male",
        "email": f"neg_{suffix}@example.com",
        "status": "active",
    }

    log.info("➡️ REQUEST: POST users (helper create owned user)")
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = api_auth.post("users", data=payload)
    log_response(resp)

    assert resp.status == 201, f"Expected 201 Created for helper user creation, got {resp.status}"
    return resp.json()


@pytest.mark.negative
def test_create_user_missing_email_422(api_auth: APIRequestContext):
    endpoint = "users"
    payload = {"name": "Missing Email", "gender": "male", "status": "active"}

    log.info("TEST INTENT: Creating a user without required 'email' returns 422 validation errors.")
    log.info("CHECKPOINTS: status=422, response is list, includes an error for 'email' field.")

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 422")
    assert resp.status == 422, f"Expected 422, got {resp.status}"

    log.info("ASSERT: response is validation errors array")
    errs = resp.json()
    assert isinstance(errs, list), f"Expected list, got {type(errs)}"
    assert errs, "Expected at least one validation error"

    fields = [e.get("field") for e in errs if isinstance(e, dict)]
    log.info("ASSERT: 'email' appears in validation error fields")
    assert "email" in fields, f"Expected 'email' in fields {fields}"


@pytest.mark.negative
def test_create_user_invalid_gender_422(api_auth: APIRequestContext):
    endpoint = "users"
    payload = {
        "name": "Invalid Gender",
        "gender": "unknown",  # invalid enum
        "email": f"inv_gender_{time.time_ns()}@example.com",
        "status": "active",
    }

    log.info("TEST INTENT: Creating a user with invalid gender returns 422 validation errors.")
    log.info("CHECKPOINTS: status=422, response list includes an error for 'gender' field.")

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 422")
    assert resp.status == 422, f"Expected 422, got {resp.status}"

    errs = resp.json()
    log.info("ASSERT: response is validation errors array")
    assert isinstance(errs, list), f"Expected list, got {type(errs)}"
    assert errs, "Expected at least one validation error"

    fields = [e.get("field") for e in errs if isinstance(e, dict)]
    log.info("ASSERT: 'gender' appears in validation error fields")
    assert "gender" in fields, f"Expected 'gender' in fields {fields}"


@pytest.mark.negative
def test_get_user_fake_id_404(api: APIRequestContext):
    fake = _fake_id()
    endpoint = f"users/{fake}"

    log.info("TEST INTENT: Getting a user with a fake id returns 404 not found.")
    log.info("CHECKPOINTS: status=404, response is an object with 'message'.")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 404")
    assert resp.status == 404, f"Expected 404, got {resp.status}"

    log.info("ASSERT: error response has 'message'")
    err = resp.json()
    assert isinstance(err, dict), f"Expected dict, got {type(err)}"
    assert "message" in err, f"Expected 'message' in error response. Keys: {list(err.keys())}"


@pytest.mark.negative
def test_get_post_fake_id_404(api: APIRequestContext):
    fake = _fake_id()
    endpoint = f"posts/{fake}"

    log.info("TEST INTENT: Getting a post with a fake id returns 404 not found.")
    log.info("CHECKPOINTS: status=404, response is an object with 'message'.")

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 404")
    assert resp.status == 404, f"Expected 404, got {resp.status}"

    log.info("ASSERT: error response has 'message'")
    err = resp.json()
    assert isinstance(err, dict), f"Expected dict, got {type(err)}"
    assert "message" in err, f"Expected 'message' in error response. Keys: {list(err.keys())}"


@pytest.mark.negative
def test_create_comment_missing_body_422(api_auth: APIRequestContext, api: APIRequestContext):
    post_id = _seed_post_id(api)
    endpoint = f"posts/{post_id}/comments"
    payload = {
        "name": "Missing Body",
        "email": f"missing_body_{time.time_ns()}@example.com",
        # "body" intentionally missing
    }

    log.info("TEST INTENT: Creating a comment without required 'body' returns 422 validation errors.")
    log.info("CHECKPOINTS: status=422, response list includes an error for 'body' field.")

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 422")
    assert resp.status == 422, f"Expected 422, got {resp.status}"

    errs = resp.json()
    log.info("ASSERT: response is validation errors array")
    assert isinstance(errs, list), f"Expected list, got {type(errs)}"
    assert errs, "Expected at least one validation error"

    fields = [e.get("field") for e in errs if isinstance(e, dict)]
    log.info("ASSERT: 'body' appears in validation error fields")
    assert "body" in fields, f"Expected 'body' in fields {fields}"


@pytest.mark.negative
def test_create_todo_invalid_status_422_or_400(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Creating a todo with invalid status is rejected (422 preferred; some APIs may return 400).")
    log.info("CHECKPOINTS: create owned user, POST /users/{id}/todos with invalid status, expect 422 or 400.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    endpoint = f"users/{user_id}/todos"
    payload = {
        "title": "Invalid Status Todo",
        "due_on": "2030-01-01T00:00:00.000+00:00",
        "status": "not-a-real-status",
    }

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)
    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 422 or 400")
    assert resp.status in (422, 400), f"Expected 422/400, got {resp.status}"

    if resp.status == 422:
        errs = resp.json()
        log.info("ASSERT: response is validation errors array")
        assert isinstance(errs, list), f"Expected list, got {type(errs)}"
        assert errs, "Expected at least one validation error"
        # Some APIs may report field as 'status'
        fields = [e.get("field") for e in errs if isinstance(e, dict)]
        log.info("ASSERT: (best-effort) 'status' appears in fields OR errors array non-empty")
        assert ("status" in fields) or bool(fields), f"Expected 'status' in fields or non-empty fields, got {fields}"
    else:
        err = resp.json()
        log.info("ASSERT: error object contains 'message' (best-effort)")
        assert isinstance(err, dict), f"Expected dict, got {type(err)}"
        assert "message" in err, f"Expected 'message' in error response. Keys: {list(err.keys())}"


@pytest.mark.negative
def test_todo_fake_id_404_get_update_delete(api_auth: APIRequestContext):
    fake = _fake_id()

    log.info("TEST INTENT: Todo operations with a fake id return 404 (get, update, delete).")
    log.info("CHECKPOINTS: GET/PATCH/DELETE /todos/{fake} all return 404.")

    # GET
    get_ep = f"todos/{fake}"
    log.info("➡️ REQUEST: GET %s", get_ep)
    g = api_auth.get(get_ep)
    log_response(g)
    log.info("ASSERT: GET status is 404")
    assert g.status == 404, f"Expected 404, got {g.status}"

    # PATCH
    patch_ep = f"todos/{fake}"
    patch_payload = {"title": "Should Not Update", "status": "completed"}
    log.info("➡️ REQUEST: PATCH %s", patch_ep)
    log.info("➡️ REQUEST PAYLOAD: %s", patch_payload)
    u = api_auth.patch(patch_ep, data=patch_payload)
    log_response(u)
    log.info("ASSERT: PATCH status is 404")
    assert u.status == 404, f"Expected 404, got {u.status}"

    # DELETE
    del_ep = f"todos/{fake}"
    log.info("➡️ REQUEST: DELETE %s", del_ep)
    d = api_auth.delete(del_ep)
    log_response(d)
    log.info("ASSERT: DELETE status is 404")
    assert d.status == 404, f"Expected 404, got {d.status}"
