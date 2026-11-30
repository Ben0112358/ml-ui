import json
import stat

import pytest

from ml_ui.board_meeting_protocol.utils.history_store import (
    HistoryStoreError,
    has_history,
    history_path,
    load_history,
    save_history,
)


def _row() -> dict:
    return {
        "left": {"filename": "notes.docx", "content_base64": "YQ=="},
        "middle": {"filename": "done.pdf", "content_base64": "Yg=="},
        "feedback": "hello",
        "note": "context",
    }


def test_history_round_trip_overwrites_one_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    save_history("writing", [_row()])
    path = history_path("writing")
    local = tmp_path / ".local" / "board_meeting_protocol"
    assert path == local / "writing.json"
    assert "ml_ui" not in path.parts
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(local.stat().st_mode) == 0o700
    assert load_history("writing") == [_row()]
    save_history("writing", [])
    assert load_history("writing") == []
    assert load_history("reviewing") is None
    assert has_history("writing")
    assert not has_history("reviewing")


def test_corrupt_history_file_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    path = history_path("writing")
    path.parent.mkdir(parents=True, mode=0o700)
    path.write_text("{", encoding="utf-8")
    with pytest.raises(HistoryStoreError, match="could not read writing.json"):
        load_history("writing")


def test_history_save_refuses_without_a_root(monkeypatch):
    monkeypatch.delenv("ML_HOMELAB_ROOT", raising=False)
    with pytest.raises(HistoryStoreError):
        save_history("writing", [])


def test_history_save_wraps_a_blocked_store_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    blocker = tmp_path / ".local" / "board_meeting_protocol"
    blocker.parent.mkdir()
    blocker.write_text("not a directory", encoding="utf-8")
    with pytest.raises(
        HistoryStoreError, match="could not write writing.json"
    ):
        save_history("writing", [_row()])


def test_history_save_wraps_an_unwritable_history_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    path = history_path("writing")
    path.mkdir(parents=True, mode=0o700)
    with pytest.raises(
        HistoryStoreError, match="could not write writing.json"
    ):
        save_history("writing", [_row()])


def test_history_save_keeps_only_the_first_three_rows(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    rows = [dict(_row(), note=f"row {index}") for index in range(4)]
    save_history("writing", rows)
    path = history_path("writing")
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert [row["note"] for row in stored["rows"]] == [
        "row 0",
        "row 1",
        "row 2",
    ]


def test_history_load_keeps_three_dict_rows(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    path = history_path("writing")
    path.parent.mkdir(parents=True, mode=0o700)
    rows = [dict(_row(), note=f"row {index}") for index in range(4)]
    stored = {"rows": [rows[0], "not a row", rows[1], rows[2], rows[3]]}
    path.write_text(json.dumps(stored), encoding="utf-8")
    loaded = load_history("writing")
    assert [row["note"] for row in loaded] == ["row 0", "row 1"]


@pytest.mark.parametrize(
    "stored", [[], {"rows": None}, {"rows": {"left": None}}, {}]
)
def test_history_load_without_a_row_list_is_empty(
    tmp_path, monkeypatch, stored
):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    path = history_path("writing")
    path.parent.mkdir(parents=True, mode=0o700)
    path.write_text(json.dumps(stored), encoding="utf-8")
    assert load_history("writing") == []


def test_history_load_drops_incomplete_documents(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_HOMELAB_ROOT", str(tmp_path))
    path = history_path("writing")
    path.parent.mkdir(parents=True, mode=0o700)
    row = {
        "left": {"filename": "notes.docx", "content_base64": ""},
        "middle": "done.pdf",
        "feedback": "  hello\n",
        "note": None,
    }
    path.write_text(json.dumps({"rows": [row]}), encoding="utf-8")
    assert load_history("writing") == [
        {"left": None, "middle": None, "feedback": "hello", "note": ""}
    ]
