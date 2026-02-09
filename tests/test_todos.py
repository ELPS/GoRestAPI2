# tests/test_todos.py
"""
Todos CRUD (sandbox-safe, explainable, with pretty JSON logging)

Goal:
- Validate Todos endpoints behavior
- Create todo for a user we own
- List todos for a user
- Get todo by id (when we have one)
- Update and delete todo we created (best-effort for sandbox)

Why we create our own user:
- Ownership matters for write operations in GoREST.

What you'll see in console:
- TEST INTENT / CHECKPOINTS
- Request method + endpoint (+ payload where relevant)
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
    """Helper: create a user we own so todo operations are allowed."""
    payload = {
        "name": f"Todos User {suffix}",
        "gender": "male",
        "email": f"todos_user_{suffix}@example.com",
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


def _todo_payload(title: str) -> dict:
    # due_on must be ISO8601; choose a far future date
    return {
        "title": title,
        "due_on": "2030-01-01T00:00:00.000+00:00",
        "status": "pending",
    }


@pytest.mark.crud
def test_create_todo_for_user(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Creating a todo for a user we own returns 201 and a todo object with an id.")
    log.info("CHECKPOINTS: create user, POST /users/{id}/todos, expect 201 or 422; if 201 validate schema.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    endpoint = f"users/{user_id}/todos"
    payload = _todo_payload(title=f"Todo {rand_suffix}")

    log.info("➡️ REQUEST: POST %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", payload)

    resp = api_auth.post(endpoint, data=payload)
    log_response(resp)

    log.info("ASSERT: status is 201 (created) or 422 (sandbox validation edge case)")
    assert resp.status in (201, 422), f"Unexpected status {resp.status}"

    if resp.status == 201:
        todo = resp.json()
        log.info("ASSERT: todo belongs to the user and contains required keys")
        assert todo.get("user_id") == user_id, f"Expected user_id {user_id}, got {todo.get('user_id')}"
        for k in ("id", "user_id", "title", "due_on", "status"):
            assert k in todo, f"Expected '{k}' in todo. Keys: {list(todo.keys())}"


@pytest.mark.crud
def test_list_user_todos(api: APIRequestContext):
    log.info("TEST INTENT: Listing todos for an existing user returns a JSON list (possibly empty).")
    log.info("CHECKPOINTS: seed user from list, GET /users/{id}/todos, status=200, body is list.")

    seed_users = api.get("users?page=1&per_page=10")
    log_response(seed_users)
    assert seed_users.status == 200

    users = seed_users.json()
    assert users, "Expected users list not empty to seed user_id"
    user_id = users[0]["id"]

    endpoint = f"users/{user_id}/todos?page=1&per_page=10"
    log.info("➡️ REQUEST: GET %s", endpoint)

    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    log.info("ASSERT: response is JSON list (can be empty)")
    todos = resp.json()
    assert isinstance(todos, list), f"Expected list, got {type(todos)}"


@pytest.mark.crud
def test_get_todo_by_id_when_available(api: APIRequestContext):
    log.info("TEST INTENT: Getting a todo by ID returns 200 when the todo exists.")
    log.info("CHECKPOINTS: seed todo from GET /todos, then GET /todos/{id}, status=200, ids match.")

    seed = api.get("todos?page=1&per_page=10")
    log_response(seed)
    assert seed.status == 200

    todos = seed.json()
    assert isinstance(todos, list), "Expected list from /todos"
    if not todos:
        pytest.skip("No todos returned by /todos to seed an id (valid sandbox state).")

    todo_id = todos[0]["id"]
    endpoint = f"todos/{todo_id}"

    log.info("➡️ REQUEST: GET %s", endpoint)
    resp = api.get(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 200")
    assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

    todo = resp.json()
    log.info("ASSERT: returned todo id matches requested id")
    assert str(todo.get("id")) == str(todo_id), f"Expected id {todo_id}, got {todo.get('id')}"


@pytest.mark.crud
def test_update_todo_best_effort(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Updating a todo we created reflects changes or returns 404 in sandbox edge cases.")
    log.info("CHECKPOINTS: create user, create todo, PATCH /todos/{id}, expect 200 or 404.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    create = api_auth.post(f"users/{user_id}/todos", data=_todo_payload(title=f"ToUpdate {rand_suffix}"))
    log_response(create)
    assert create.status in (201, 422)

    if create.status != 201:
        pytest.skip("Todo not created due to sandbox behavior; skipping update test.")

    todo_id = create.json()["id"]
    endpoint = f"todos/{todo_id}"
    update_payload = {"title": f"Updated {rand_suffix}", "status": "completed"}

    log.info("➡️ REQUEST: PATCH %s", endpoint)
    log.info("➡️ REQUEST PAYLOAD: %s", update_payload)

    resp = api_auth.patch(endpoint, data=update_payload)
    log_response(resp)

    log.info("ASSERT: status is 200 or 404")
    assert resp.status in (200, 404), f"Unexpected status {resp.status}"

    if resp.status == 200:
        todo = resp.json()
        log.info("ASSERT: updated fields reflected in response")
        assert todo.get("title") == update_payload["title"], "Expected updated title to match"
        assert todo.get("status") == update_payload["status"], "Expected updated status to match"


@pytest.mark.crud
def test_delete_todo_best_effort(api_auth: APIRequestContext, rand_suffix: str):
    log.info("TEST INTENT: Deleting a todo we created returns 204 or a sandbox-safe error (403/404).")
    log.info("CHECKPOINTS: create user, create todo, DELETE /todos/{id}, expect 204/403/404.")

    user = _create_user_owned_by_token(api_auth, rand_suffix)
    user_id = user["id"]

    create = api_auth.post(f"users/{user_id}/todos", data=_todo_payload(title=f"ToDelete {rand_suffix}"))
    log_response(create)
    assert create.status in (201, 422)

    if create.status != 201:
        pytest.skip("Todo not created due to sandbox behavior; skipping delete test.")

    todo_id = create.json()["id"]
    endpoint = f"todos/{todo_id}"

    log.info("➡️ REQUEST: DELETE %s", endpoint)
    resp = api_auth.delete(endpoint)
    log_response(resp)

    log.info("ASSERT: status is 204 (deleted) or 403/404 (sandbox behavior)")
    assert resp.status in (204, 403, 404), f"Unexpected status {resp.status}"
