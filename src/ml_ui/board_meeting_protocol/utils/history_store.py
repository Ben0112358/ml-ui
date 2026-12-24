import json
import os
from pathlib import Path

_MODES = {"writing", "reviewing"}


class HistoryStoreError(RuntimeError):
    """Raised when history storage fails validation or file I/O."""


def history_path(mode: str, root: str | None = None) -> Path:
    """Return the JSON file path for a mode's saved history.

    The file lives at ``<root>/.local/board_meeting_protocol/<mode>.json``,
    falling back to ``ML_HOMELAB_ROOT`` when ``root`` is None. Raises
    HistoryStoreError if ``mode`` is not ``"writing"`` or ``"reviewing"``
    or if the resolved root is empty.
    """
    if mode not in _MODES:
        raise HistoryStoreError("mode must be writing or reviewing")
    return _store_dir(root) / f"{mode}.json"


def save_history(mode: str, rows: list[dict], root: str | None = None) -> None:
    """Persist up to the first three history rows for ``mode``.

    Each row is normalized to ``left`` and ``middle`` document parts (None
    when incomplete) plus stripped ``feedback`` and ``note`` strings.
    Creates the store directory with mode 0o700 and writes the file with
    mode 0o600. Uses ``ML_HOMELAB_ROOT`` when ``root`` is None. Raises
    HistoryStoreError if ``mode`` is invalid, no root is configured, or
    writing fails.
    """
    directory = _store_dir(root)
    path = history_path(mode, root)
    payload = {"rows": [_stored_row(row) for row in rows[:3]]}
    try:
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        directory.chmod(0o700)
        _write_private(path, json.dumps(payload))
    except OSError as exc:
        raise HistoryStoreError(f"could not write {path.name}") from exc


def load_history(mode: str, root: str | None = None) -> list[dict] | None:
    """Load saved history rows for ``mode``.

    Returns None when no history file exists, or ``[]`` when the stored
    JSON has no ``rows`` list. Otherwise returns each dict among the first
    three entries of ``rows``, normalized the same way as
    ``save_history``. Uses ``ML_HOMELAB_ROOT`` when ``root`` is None.
    Raises HistoryStoreError if ``mode`` is invalid, no root is
    configured, or the file cannot be read or parsed as JSON.
    """
    path = history_path(mode, root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HistoryStoreError(f"could not read {path.name}") from exc
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    return [_stored_row(row) for row in rows[:3] if isinstance(row, dict)]


def has_history(mode: str, root: str | None = None) -> bool:
    """Return True if a saved history file exists for ``mode``.

    Returns False when no file exists, ``mode`` is invalid, or no root is
    configured, instead of raising HistoryStoreError.
    """
    try:
        return history_path(mode, root).is_file()
    except HistoryStoreError:
        return False


def _store_dir(root: str | None) -> Path:
    base = root if root is not None else os.environ.get("ML_HOMELAB_ROOT", "")
    base = str(base).strip()
    if not base:
        raise HistoryStoreError("ML_HOMELAB_ROOT is not set")
    return Path(base) / ".local" / "board_meeting_protocol"


def _stored_row(row: dict) -> dict:
    return {
        "left": _part(row.get("left")),
        "middle": _part(row.get("middle")),
        "feedback": str(row.get("feedback") or "").strip(),
        "note": str(row.get("note") or "").strip(),
    }


def _part(value: object) -> dict | None:
    if not isinstance(value, dict):
        return None
    filename = str(value.get("filename") or "")
    content = str(value.get("content_base64") or "")
    if not filename or not content:
        return None
    return {"filename": filename, "content_base64": content}


def _write_private(path: Path, text: str) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.chmod(path, 0o600)
