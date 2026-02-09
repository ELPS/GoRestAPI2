# tests/test_comments.py
"""
Comments CRUD (sandbox-safe, explainable, with pretty JSON logging)

Goal:
- Validate Comments endpoints behavior
- Create comments for an existing (seeded) post
- List comments for a post
- Delete a comment we created (best-effort)

Why we seed posts:
- GoREST sandbox can be inconsistent with read-after-write. Seeding from GET /posts is more stable.

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint (+ payload where relevant)
- Pretty-printed JSON response (or text fallback)
- Clear ASSERT messages

Env vars:
- BASE_URL
- GOREST_TOKEN (required for create/delete)
"""

from __future__ import annotations

import logging

import pytest
from playwright.sync_api import APIRequestContext

from tests.utils.logging_helpers import log_response

log = logging.getLogger(__name__)


def _seed_post_id(api: APIRequestContext) -> int:
    """Helper: seed a post_id from the public posts list (stable)."""
    seed_endpoint = "posts?page=1&per_page=10"

    log.info("➡️ REQUEST: GET %s (seed post id)", seed_endpoint)
    seed_resp = api.get(seed_endpoint)
    log_response(seed_resp)

    assert seed_resp.status == 200, f"Expected 200 when seeding posts, got {seed_resp.status}"
    posts = seed_resp.json()
    assert isinstance(posts, list) and posts, "Expected non-empty posts list to seed post_id"

    post_id = posts[0]["id"]
    assert post_id is not None, "Seeded post_id is None"
    return int(post_id)


@pytest.mark.crud
def test_seed_post_for_comment(api: APIRequestContext):
    log.info("TEST INTENT: Confirm we can seed a post id from the posts list.")
    log.info("CHECKPOINTS: GET /posts returns 200, JSON list is non-empty, first item contains id.")

    post_id = _seed_post_id(api)
    log.info("ASSERT: seeded post id is a positive integer")
    assert isinstance(post_id, int) and post_id > 0


@pytest.mark.crud
def test_create_comment_for_seeded_post(api_auth: APIRequestContext, api: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Creating a comment for a seeded post returns 201 or 422 (sandbox validation edge cases).")
    log.info("CHECKPOINTS: seed post id, POST /posts/{id}/comments, expect 201 or 422; if 201, validate schema.")

    post_id = _seed_post_id(api)

    endpoint = f"posts/{post_id}/comments"
    payload = {
        "name": f"Commenter {rand_suffix}",
        "email": f"commenter_{rand_suffix}@example.com",
        "body": f"Comment body {rand_suffix}",
    }

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)

    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 201 (created) or 422 (validation)")
    assert resp.status in (201, 422), f"Unexpected status {resp.status}"

    if resp.status == 201:
        comment = resp.json()

        log.info("ASSERT: comment belongs to seeded post and has required fields")
        assert int(comment.get("post_id")) == post_id, f"Expected post_id {post_id}, got {comment.get('post_id')}"
        for k in ("id", "post_id", "name", "email", "body"):
            assert k in comment, f"Expected '{k}' in comment. Keys: {list(comment.keys())}"


@pytest.mark.crud
def test_list_comments_for_post(api: APIRequestContext):
    log.info("TEST INTENT: Listing comments for a post returns a JSON list (possibly empty).")
    log.info("CHECKPOINTS: seed post id, GET /posts/{id}/comments returns 200 and JSON list.")

    post_id = _seed_post_id(api)

    endpoint = f"posts/{post_id}/comments?page=1&per_page=10"
    log.info("➡️ REQUEST: GET %s", endpoint)

    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response is JSON list (can be empty)")
    comments = resp.json()
    assert isinstance(comments, list), f"Expected list, got {type(comments)}"

    if comments:
        log.info("ASSERT: if non-empty, each comment has required keys and correct post_id")
        for c in comments:
            assert int(c.get("post_id")) == post_id, f"Expected post_id {post_id}, got {c.get('post_id')}"
            for k in ("id", "post_id", "name", "email", "body"):
                assert k in c, f"Expected '{k}' in comment. Keys: {list(c.keys())}"


@pytest.mark.crud
def test_delete_comment_best_effort(api_auth: APIRequestContext, api: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Deleting a comment we created returns 204 or a sandbox-safe error (403/404).")
    log.info("CHECKPOINTS: seed post id, create comment, DELETE /comments/{id}, expect 204/403/404.")

    post_id = _seed_post_id(api)

    # Create a comment we can attempt to delete
    create_endpoint = f"posts/{post_id}/comments"
    create_payload = {
        "name": f"Delete Comment {rand_suffix}",
        "email": f"del_comment_{rand_suffix}@example.com",
        "body": "x",
    }

    log.info("➡️ REQUEST: POST %s (create comment for delete)", create_endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", create_payload)

    create_resp = api_auth.post(create_endpoint, data=create_payload)
    log_response(create_resp)

    assert create_resp.status in (201, 422), f"Unexpected create status {create_resp.status}"
    if create_resp.status != 201:
        pytest.skip("Could not create comment in sandbox; skipping delete test.")

    comment_id = create_resp.json()["id"]

    delete_endpoint = f"comments/{comment_id}"
    log.info("➡️ REQUEST: DELETE %s", delete_endpoint)

    del_resp = api_auth.delete(delete_endpoint)
    log_response(del_resp)

    log.info("ASSERT: status is 204 (deleted) or 403/404 (sandbox behavior)")
    assert del_resp.status in (204, 403, 404), f"Unexpected delete status {del_resp.status}"
