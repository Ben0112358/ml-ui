import importlib

import pytest


def test_config_raises_when_logs_dir_unset(ml_ui_env, monkeypatch):
    import ml_ui.config as config

    monkeypatch.delenv("CONFIG_PATH", raising=False)
    monkeypatch.delenv("LOGS_DIR")
    with pytest.raises(RuntimeError, match="LOGS_DIR"):
        importlib.reload(config)
