from __future__ import annotations

import json
import logging
from playwright.sync_api import APIResponse

log = logging.getLogger(__name__)


def log_response(resp: APIResponse) -> None:
    """
    Logs HTTP response in a readable way.
    - Pretty-prints JSON if possible
    - Falls back to raw text otherwise
    """
    log.info("⬅️ STATUS: %s", resp.status)

    try:
        data = resp.json()
        pretty = json.dumps(data, indent=2, ensure_ascii=False)
        log.info("⬅️ RESPONSE JSON:\n%s", pretty)
    except Exception:
        log.info("⬅️ RESPONSE TEXT:\n%s", resp.text())




def log_response(resp: APIResponse) -> None:
    """
    Logs HTTP response in a readable way.
    - Pretty-prints JSON if possible
    - Falls back to raw text otherwise
    """
    log.info("⬅️ STATUS: %s", resp.status)

    try:
        data = resp.json()
        pretty = json.dumps(data, indent=2, ensure_ascii=False)
        log.info("⬅️ RESPONSE JSON:\n%s", pretty)
    except Exception:
        text = resp.text()
        # avoid logging giant HTML pages in full; still helpful for debugging
        if len(text) > 5000:
            text = text[:5000] + "\n... (truncated) ..."
        log.info("⬅️ RESPONSE TEXT:\n%s", text)
