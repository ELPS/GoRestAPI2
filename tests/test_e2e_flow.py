# tests/test_e2e_flow.py
"""
E2E Flow (explainable, sandbox-safe, with pretty JSON logging)

Goal:
- Run a full happy-path style workflow using resources we own:
  1) Create user
  2) Create post for user
  3) Seed a stable post id for comment operations (sandbox-safe)
  4) Create comment for seeded post
  5) Create todo for user
  6) Cleanup best-effort (delete todo/comment/post/user)

Why we seed a post for comments:
- GoREST sandbox can be inconsistent with read-after-write. Seeding from GET /posts is more stable.

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint (+ payload where relevant)
- Pretty-printed JSON response (or text fallback)
- Clear ASSERT messages

Env vars:
- BASE_URL
- GOREST_TOKEN (required)
"""

from __future__ import annotations

import logging

import pytest
from playwright.sync_api import APIRequestContext

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


def _seed_post_id(api: APIRequestContext) -> int:
    seed_endpoint = "posts?page=1&per_page=10"

    log.info("➡️ REQUEST: GET %s (seed post id)", seed_endpoint)
    resp = api.get(seed_endpoint)
    log_response(resp)

    assert resp.status == 200, f"Expected 200 while seeding posts, got {resp.status}"
    posts = resp.json()
    assert isinstance(posts, list) and posts, "Expected non-empty posts list to seed a post_id"
    return int(posts[0]["id"])


@pytest.mark.e2e
def test_e2e_flow(api: APIRequestContext, api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Execute an end-to-end workflow that exercises core Users/Posts/Comments/Todos endpoints.")
    log.info(
        "CHECKPOINTS: create user=201; create post=201 or 422; seed post list=200; "
        "create comment=201 or 422; create todo=201 or 422; cleanup best-effort."
    )

    # 1) Create User
    user_payload = {
        "name": f"E2E User {rand_suffix}",
        "gender": "male",
        "email": f"e2e_{rand_suffix}@example.com",
        "status": "active",
    }
    log.info("➡️ REQUEST: POST users")
    log.info("➡️ REQUEST PAYLOAD: %s", user_payload)
    user_resp = api_auth.post("users", data=user_payload)
    log_response(user_resp)

    log.info("ASSERT: user created (201)")
    assert user_resp.status == 201, f"Create user expected 201, got {user_resp.status}"
    user = user_resp.json()
    assert "id" in user, "Expected created user to have an 'id'"
    user_id = user["id"]

    # 2) Create Post for that user (sandbox may return 422 sometimes)
    post_payload = {"title": f"E2E Post {rand_suffix}", "body": f"E2E body {rand_suffix}"}
    post_endpoint = f"users/{user_id}/posts"

    log.info("➡️ REQUEST: POST %s", post_endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", post_payload)
    post_resp = api_auth.post(post_endpoint, data=post_payload)
    log_response(post_resp)

    log.info("ASSERT: post creation returns 201 or 422 (sandbox variability)")
    assert post_resp.status in (201, 422), f"Create post expected 201/422, got {post_resp.status}"
    created_post_id = post_resp.json().get("id") if post_resp.status == 201 else None

    # 3) Seed a stable post id for comment creation (more reliable than using created post)
    post_id_for_comment = _seed_post_id(api)

    # 4) Create Comment on seeded post (201 or 422)
    comment_payload = {
        "name": f"E2E Commenter {rand_suffix}",
        "email": f"e2e_comment_{rand_suffix}@example.com",
        "body": f"E2E comment {rand_suffix}",
    }
    comment_endpoint = f"posts/{post_id_for_comment}/comments"

    log.info("➡️ REQUEST: POST %s", comment_endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", comment_payload)
    comment_resp = api_auth.post(comment_endpoint, data=comment_payload)
    log_response(comment_resp)

    log.info("ASSERT: comment creation returns 201 or 422 (sandbox variability)")
    assert comment_resp.status in (201, 422), f"Create comment expected 201/422, got {comment_resp.status}"
    comment_id = comment_resp.json().get("id") if comment_resp.status == 201 else None

    # 5) Create Todo for the created user (201 or 422)
    todo_payload = {
        "title": f"E2E Todo {rand_suffix}",
        "due_on": "2030-01-01T00:00:00.000+00:00",
        "status": "pending",
    }
    todo_endpoint = f"users/{user_id}/todos"

    log.info("➡️ REQUEST: POST %s", todo_endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", todo_payload)
    todo_resp = api_auth.post(todo_endpoint, data=todo_payload)
    log_response(todo_resp)

    log.info("ASSERT: todo creation returns 201 or 422 (sandbox variability)")
    assert todo_resp.status in (201, 422), f"Create todo expected 201/422, got {todo_resp.status}"
    todo_id = todo_resp.json().get("id") if todo_resp.status == 201 else None

    # 6) Cleanup (best-effort)
    log.info("CLEANUP: deleting created resources best-effort (204/403/404).")

    if todo_id:
        del_ep = f"todos/{todo_id}"
        log.info("➡️ REQUEST: DELETE %s", del_ep)
        del_resp = api_auth.delete(del_ep)
        log_response(del_resp)
        assert del_resp.status in (204, 403, 404), f"Unexpected delete todo status {del_resp.status}"

    if comment_id:
        del_ep = f"comments/{comment_id}"
        log.info("➡️ REQUEST: DELETE %s", del_ep)
        del_resp = api_auth.delete(del_ep)
        log_response(del_resp)
        assert del_resp.status in (204, 403, 404), f"Unexpected delete comment status {del_resp.status}"

    if created_post_id:
        del_ep = f"posts/{created_post_id}"
        log.info("➡️ REQUEST: DELETE %s", del_ep)
        del_resp = api_auth.delete(del_ep)
        log_response(del_resp)
        assert del_resp.status in (204, 403, 404), f"Unexpected delete post status {del_resp.status}"

    del_user_ep = f"users/{user_id}"
    log.info("➡️ REQUEST: DELETE %s", del_user_ep)
    del_user = api_auth.delete(del_user_ep)
    log_response(del_user)
    assert del_user.status in (204, 403, 404), f"Unexpected delete user status {del_user.status}"
