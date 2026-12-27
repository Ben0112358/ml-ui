import importlib

import pytest


def test_config_raises_when_logs_dir_unset(ml_ui_env, monkeypatch):
    import ml_ui.config as config

    monkeypatch.delenv("CONFIG_PATH", raising=False)
    monkeypatch.delenv("LOGS_DIR")
    with pytest.raises(RuntimeError, match="LOGS_DIR"):
        importlib.reload(config)


def test_config_empty_file_falls_back_to_env(ml_ui_env, monkeypatch, tmp_path):
    import ml_ui.config as config

    config_file = tmp_path / "config.yaml"
    config_file.write_text("")
    monkeypatch.setenv("CONFIG_PATH", str(config_file))
    importlib.reload(config)

    assert config.CONFIG == {}
    assert config.LOGS_DIR == tmp_path / "logs/ui"


def test_config_empty_paths_falls_back_to_env(
    ml_ui_env, monkeypatch, tmp_path
):
    import ml_ui.config as config

    config_file = tmp_path / "config.yaml"
    config_file.write_text("paths:\n")
    monkeypatch.setenv("CONFIG_PATH", str(config_file))
    importlib.reload(config)

    assert config.LOGS_DIR == tmp_path / "logs/ui"


def test_config_empty_file_raises_when_logs_dir_unset(
    ml_ui_env, monkeypatch, tmp_path
):
    import ml_ui.config as config

    config_file = tmp_path / "config.yaml"
    config_file.write_text("")
    monkeypatch.setenv("CONFIG_PATH", str(config_file))
    monkeypatch.delenv("LOGS_DIR")
    with pytest.raises(RuntimeError, match="LOGS_DIR"):
        importlib.reload(config)
