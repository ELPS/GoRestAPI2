# tests/test_posts.py
"""
Posts CRUD (sandbox-safe, explainable, with pretty JSON logging)

Goal:
- Validate Posts endpoints behavior
- Ensure posts can be created for owned users
- Validate list, get-by-id, update, and delete flows safely in GoREST sandbox

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint
- Pretty-printed JSON response (or text fallback)
- Clear ASSERT messages

Env vars:
- BASE_URL
- GOREST_TOKEN (required for create/update/delete)
"""

from __future__ import annotations

import logging

import pytest
from playwright.sync_api import APIRequestContext

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


def _create_user_owned_by_token(api_auth: APIRequestContext, suffix: str) -> dict:
    """Helper: create a user we own so post operations are allowed."""
    payload = {
        "name": f"Posts User {suffix}",
        "gender": "male",
        "email": f"posts_user_{suffix}@example.com",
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


@pytest.mark.crud
def test_create_post_for_user(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Creating a post for a user we own succeeds or returns a valid validation error.")
    log.info("CHECKPOINTS: create user, POST /users/{id}/posts, expect 201 or 422.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    endpoint = f"users/{user_id}/posts"
    payload = {
        "title": f"Post {rand_suffix}",
        "body": f"Post body {rand_suffix}",
    }

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)

    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 201 (created) or 422 (sandbox validation edge case)")
    assert resp.status in (201, 422), f"Unexpected status {resp.status}"

    if resp.status == 201:
        post = resp.json()
        log.info("ASSERT: created post belongs to requested user")
        assert post.get("user_id") == user_id, f"Expected user_id {user_id}, got {post.get('user_id')}"
        assert "id" in post, "Expected created post to have an id"


@pytest.mark.crud
def test_list_user_posts_paginated(api: APIRequestContext):
    log.info("TEST INTENT: Listing posts for an existing user returns a JSON list (possibly empty).")
    log.info("CHECKPOINTS: seed user from list, GET /users/{id}/posts, status=200, body is list.")

    seed_resp = api.get("users?page=1&per_page=10")
    log_response(seed_resp)
    assert seed_resp.status == 200

    users = seed_resp.json()
    assert users, "Expected users list not empty to seed user_id"
    user_id = users[0]["id"]

    endpoint = f"users/{user_id}/posts?page=1&per_page=5"
    log.info("➡️ REQUEST: GET %s", endpoint)

    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status code is 200")
    assert resp.status == 200

    log.info("ASSERT: response is a JSON list (can be empty)")
    posts = resp.json()
    assert isinstance(posts, list), f"Expected list, got {type(posts)}"


@pytest.mark.crud
def test_get_post_by_id_sandbox_safe(api: APIRequestContext):
    log.info("TEST INTENT: Getting a post by ID returns 200 if it exists, otherwise 404.")
    log.info("CHECKPOINTS: seed post from list, GET /posts/{id}, status=200, ids match.")

    seed_resp = api.get("posts?page=1&per_page=10")
    log_response(seed_resp)
    assert seed_resp.status == 200

    posts = seed_resp.json()
    assert posts, "Expected posts list not empty to seed post_id"

    post_id = posts[0]["id"]
    endpoint = f"posts/{post_id}"

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 200")
    assert resp.status == 200

    post = resp.json()
    log.info("ASSERT: returned post id matches requested id")
    assert str(post.get("id")) == str(post_id), f"Expected id {post_id}, got {post.get('id')}"


@pytest.mark.crud
def test_update_post_best_effort(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Updating a post we own reflects changes or returns 404 in sandbox edge cases.")
    log.info("CHECKPOINTS: create user, create post, PATCH /posts/{id}, expect 200 or 404.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    create_resp = api_auth.post(
        f"users/{user_id}/posts",
        data={"title": f"Original {rand_suffix}", "body": "Original body"},
    )
    log_response(create_resp)
    assert create_resp.status in (201, 422)

    if create_resp.status != 201:
        pytest.skip("Post not created due to sandbox behavior; skipping update test.")

    post_id = create_resp.json()["id"]
    endpoint = f"posts/{post_id}"
    update_payload = {"title": f"Updated {rand_suffix}"}

    log.info("➡️ REQUEST: PATCH %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", update_payload)

    resp = api_auth.patch(endpoint, data=update_payload)
    log_response(resp)

    log.info("ASSERT: status is 200 or 404")
    assert resp.status in (200, 404), f"Unexpected status {resp.status}"

    if resp.status == 200:
        updated = resp.json()
        log.info("ASSERT: title updated")
        assert updated.get("title") == update_payload["title"]


@pytest.mark.crud
def test_delete_post_best_effort(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Deleting a post we own returns 204 or a valid sandbox error.")
    log.info("CHECKPOINTS: create user, create post, DELETE /posts/{id}, expect 204/403/404.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    create_resp = api_auth.post(
        f"users/{user_id}/posts",
        data={"title": f"To Delete {rand_suffix}", "body": "Delete me"},
    )
    log_response(create_resp)
    assert create_resp.status in (201, 422)

    if create_resp.status != 201:
        pytest.skip("Post not created due to sandbox behavior; skipping delete test.")

    post_id = create_resp.json()["id"]
    endpoint = f"posts/{post_id}"

    log.info("➡️ REQUEST: DELETE %s", endpoint)
    resp = api_auth.delete(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 204 (deleted) or 403/404 (sandbox behavior)")
    assert resp.status in (204, 403, 404), f"Unexpected status {resp.status}"
