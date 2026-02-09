"""
Assumptions / TODOs:
- GoREST is a shared sandbox; persistence/read-after-write is not guaranteed.
- Some update/delete operations may return 404 even after create; tests allow that where appropriate.

Env vars:
- BASE_URL (default: https://gorest.co.in/public/v2)
- GOREST_TOKEN (required for authenticated write tests)
- MAX_RESPONSE_MS (default: 1500)

How to run:
- python -m venv .venv && source .venv/bin/activate
- pip install -r requirements.txt
- playwright install
- export GOREST_TOKEN="..."
- pytest
"""
from __future__ import annotations

import os
import random
import time
from dataclasses import dataclass
from typing import Optional

import pytest
from playwright.sync_api import APIRequestContext, Playwright, sync_playwright


@dataclass(frozen=True)
class Settings:
    base_url: str
    token: Optional[str]
    max_response_ms: int


def _normalize_base_url(raw: str) -> str:
    """
    Playwright base_url behaves like browser URL resolution.
    If base_url does NOT end with '/', the last segment is treated as a file and can be replaced.
    We force a trailing '/' so:
      base_url = https://gorest.co.in/public/v2/
      get("users") -> https://gorest.co.in/public/v2/users
    """
    raw = raw.strip()
    raw = raw.rstrip("/")  # remove extras
    return raw + "/"       # enforce exactly one trailing slash


@pytest.fixture(scope="session")
def settings() -> Settings:
    base_url_raw = os.getenv("BASE_URL", "https://gorest.co.in/public/v2")
    base_url = _normalize_base_url(base_url_raw)

    token = os.getenv("GOREST_TOKEN")
    max_ms = int(os.getenv("MAX_RESPONSE_MS", "1500"))
    return Settings(base_url=base_url, token=token, max_response_ms=max_ms)


@pytest.fixture(scope="session")
def playwright_instance() -> Playwright:
    with sync_playwright() as p:
        yield p


@pytest.fixture(scope="session")
def api(playwright_instance: Playwright, settings: Settings) -> APIRequestContext:
    # IMPORTANT: when using base_url, request paths must be RELATIVE (no leading "/")
    ctx = playwright_instance.request.new_context(base_url=settings.base_url)
    yield ctx
    ctx.dispose()


@pytest.fixture(scope="session")
def api_auth(playwright_instance: Playwright, settings: Settings) -> APIRequestContext:
    if not settings.token:
        pytest.skip("GOREST_TOKEN not set; skipping authenticated tests.")
    ctx = playwright_instance.request.new_context(
        base_url=settings.base_url,
        extra_http_headers={"Authorization": f"Bearer {settings.token}"},
    )
    yield ctx
    ctx.dispose()


@pytest.fixture()
def rand_suffix() -> str:
    return f"{int(time.time()*1000)}-{random.randint(10000,99999)}"
