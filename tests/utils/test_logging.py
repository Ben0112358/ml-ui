import logging
from pathlib import Path

import pytest

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"


def test_setup_logging_runs(ml_ui_env):
    from ml_ui.utils.logging import setup_logging

    setup_logging()


class FakeStream:
    def __init__(self):
        self.text = ""

    def write(self, text):
        self.text += text

    def flush(self):
        pass


@pytest.fixture
def fresh_root_logger():
    """Give the test a root logger without handlers, then restore it.

    pytest adds its log capture handlers when the test body starts, so
    the handlers are cleared here and the test calls
    ``fresh_root_logger()`` as its first step.
    """
    root = logging.getLogger()
    saved_handlers = list(root.handlers)
    saved_level = root.level

    def clear():
        root.handlers[:] = []
        return root

    try:
        yield clear
    finally:
        for handler in root.handlers:
            if handler not in saved_handlers:
                handler.close()
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)


def _added_handlers(root):
    console = [h for h in root.handlers if type(h) is logging.StreamHandler]
    files = [h for h in root.handlers if isinstance(h, logging.FileHandler)]
    return console, files


def test_setup_logging_sets_root_level_to_debug(ml_ui_env, fresh_root_logger):
    from ml_ui.utils.logging import setup_logging

    root = fresh_root_logger()
    root.addHandler(logging.NullHandler())
    root.setLevel(logging.WARNING)

    logger = setup_logging()

    assert logger is root
    assert logger.level == logging.DEBUG


def test_setup_logging_adds_console_and_file_handlers(
    ml_ui_env, fresh_root_logger
):
    import ml_ui.config as config
    from ml_ui.utils.logging import setup_logging

    root = fresh_root_logger()
    config.LOGS_DIR.mkdir(parents=True)

    setup_logging()

    console, files = _added_handlers(root)
    assert len(root.handlers) == 2
    assert len(console) == 1
    assert len(files) == 1
    assert console[0].level == logging.INFO
    assert files[0].level == logging.DEBUG


def test_setup_logging_handlers_use_the_same_format(
    ml_ui_env, fresh_root_logger
):
    import ml_ui.config as config
    from ml_ui.utils.logging import setup_logging

    root = fresh_root_logger()
    config.LOGS_DIR.mkdir(parents=True)

    setup_logging()

    console, files = _added_handlers(root)
    record = logging.LogRecord(
        "probe", logging.INFO, __file__, 1, "hello", None, None
    )
    for handler in (console[0], files[0]):
        assert handler.formatter is not None
        assert handler.formatter._fmt == LOG_FORMAT
        assert handler.formatter.format(record).endswith(" - INFO - hello")


def test_setup_logging_writes_debug_records_only_to_the_log_file(
    ml_ui_env, fresh_root_logger
):
    import ml_ui.config as config
    from ml_ui.utils.logging import setup_logging

    root = fresh_root_logger()
    config.LOGS_DIR.mkdir(parents=True)
    logger = setup_logging()
    console, files = _added_handlers(root)
    stream = FakeStream()
    console[0].setStream(stream)

    logger.debug("debug message")
    logger.info("info message")
    files[0].flush()

    log_path = config.LOGS_DIR / (f"logs_{config.ENV_VAR_OUTPUT_SUFFIX}.log")
    file_text = log_path.read_text(encoding="utf-8")
    assert "debug message" in file_text
    assert "info message" in file_text
    assert "debug message" not in stream.text
    assert "info message" in stream.text
    assert Path(files[0].baseFilename) == log_path.resolve()


def test_setup_logging_keeps_existing_handlers(ml_ui_env, fresh_root_logger):
    from ml_ui.utils.logging import setup_logging

    root = fresh_root_logger()
    existing = logging.NullHandler()
    root.addHandler(existing)

    setup_logging()

    assert root.handlers == [existing]
