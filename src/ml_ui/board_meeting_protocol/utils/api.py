import base64
import os
from typing import Any

import requests


def serving_base_url() -> str:
    """Resolve the serving base URL from the environment.

    Resolution order:

    1. ``SERVING_URL``, if non-empty, with trailing slashes removed.
    2. Inside a Docker container (``/.dockerenv`` exists):
       ``http://serving:8000``.
    3. Otherwise ``http://127.0.0.1:<SERVING_PORT>``, where
       ``SERVING_PORT`` defaults to 8000.

    ``SERVING_URL`` is not validated.
    """
    explicit = os.environ.get("SERVING_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    if os.path.exists("/.dockerenv"):
        return "http://serving:8000"
    port = os.environ.get("SERVING_PORT", "8000").strip() or "8000"
    return f"http://127.0.0.1:{port}"


def _resolve_base_url(base_url: str | None) -> str:
    return (base_url or serving_base_url()).rstrip("/")


def merge_options(
    fresh: dict[str, Any], cached: dict[str, Any] | None
) -> dict[str, Any]:
    """Fill empty model lists in ``fresh`` options from ``cached`` ones.

    For each backend in ``fresh`` that is available but has no models,
    the models of the backend with the same id in ``cached`` are copied
    over. ``fresh`` is modified in place and returned.
    """
    if not cached:
        return fresh
    previous = {item.get("id"): item for item in cached.get("backends") or []}
    for item in fresh.get("backends") or []:
        prior = previous.get(item.get("id")) or {}
        if (
            item.get("available")
            and not item.get("models")
            and prior.get("models")
        ):
            item["models"] = list(prior["models"])
    return fresh


def fetch_options(base_url: str | None = None) -> dict[str, Any]:
    """Fetch the backend options from ``GET /options``.

    Uses ``serving_base_url()`` when ``base_url`` is None or empty. Raises
    requests.HTTPError on an error response.
    """
    url = _resolve_base_url(base_url)
    response = requests.get(f"{url}/options", timeout=30)
    response.raise_for_status()
    return response.json()


def file_part(name: str, data: bytes) -> dict[str, str]:
    """Return a payload file part with ``filename`` and ``content_base64``."""
    encoded = base64.b64encode(data).decode("ascii")
    return {"filename": name, "content_base64": encoded}


def build_job_payload(
    mode: str,
    backend: str,
    rows: list[dict[str, Any]],
    new_input: dict[str, str],
    orchestrator_note: str,
    row_model: str | None,
    orchestrator_model: str | None,
) -> dict[str, Any]:
    """Build the ``POST /jobs`` request body.

    Each row keeps only its non-empty ``left``, ``middle``, and ``right``
    parts and its stripped ``note`` and ``feedback``; rows left empty
    are dropped. ``orchestrator_note`` is stripped, and ``row_model``
    and ``orchestrator_model`` are included only when set.
    """
    payload: dict[str, Any] = {
        "mode": mode,
        "backend": backend,
        "rows": [item for item in (_clean_row(row) for row in rows) if item],
        "new_input": new_input,
        "orchestrator_note": orchestrator_note.strip(),
    }
    if row_model:
        payload["row_model"] = row_model
    if orchestrator_model:
        payload["orchestrator_model"] = orchestrator_model
    return payload


def _clean_row(row: dict[str, Any]) -> dict[str, Any] | None:
    item: dict[str, Any] = {}
    for key in ("left", "middle", "right"):
        if row.get(key):
            item[key] = row[key]
    note = str(row.get("note") or "").strip()
    if note:
        item["note"] = note
    feedback = str(row.get("feedback") or "").strip()
    if feedback:
        item["feedback"] = feedback
    if not item:
        return None
    return item


def start_job(payload: dict[str, Any], base_url: str | None = None) -> str:
    """Start a job with ``POST /jobs`` and return its id.

    ``payload`` is usually built with ``build_job_payload``. Uses
    ``serving_base_url()`` when ``base_url`` is None or empty. Raises
    requests.HTTPError on an error response.
    """
    url = _resolve_base_url(base_url)
    response = requests.post(f"{url}/jobs", json=payload, timeout=60)
    response.raise_for_status()
    return response.json()["job_id"]


def poll_job(job_id: str, base_url: str | None = None) -> dict[str, Any]:
    """Return the current state of a job from ``GET /jobs/<job_id>``.

    Uses ``serving_base_url()`` when ``base_url`` is None or empty. Raises
    requests.HTTPError on an error response.
    """
    url = _resolve_base_url(base_url)
    response = requests.get(f"{url}/jobs/{job_id}", timeout=30)
    response.raise_for_status()
    return response.json()
