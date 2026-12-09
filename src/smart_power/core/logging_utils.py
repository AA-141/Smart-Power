"""Stdlib rotating diagnostic logger for Smart Power."""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

APP_DIR_NAME = "SmartPower"
LOG_FILE_NAME = "smart_power.log"
MAX_LOG_BYTES = 512 * 1024
BACKUP_COUNT = 2
_LOG_FORMAT = "%(asctime)s [%(levelname)s] [%(component)s] %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def default_log_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / APP_DIR_NAME / LOG_FILE_NAME
    return Path.home() / f".{APP_DIR_NAME.lower()}" / LOG_FILE_NAME


def _emit(context: str, message: str, exc: Optional[BaseException] = None,
          path: Optional[Path] = None) -> Path:
    log_path = Path(path) if path else default_log_path()
    handler: Optional[RotatingFileHandler] = None
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            str(log_path),
            maxBytes=MAX_LOG_BYTES,
            backupCount=BACKUP_COUNT,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
        exc_info = (type(exc), exc, exc.__traceback__) if exc is not None else None
        record = logging.LogRecord(
            name="smart_power",
            level=logging.ERROR,
            pathname=__file__,
            lineno=0,
            msg=message,
            args=(),
            exc_info=exc_info,
        )
        record.component = context
        handler.emit(record)
    except OSError:
        pass
    finally:
        if handler is not None:
            # Release Windows file handle immediately so worker/TUI and tests do not hold locks.
            handler.close()
    return log_path


def log_error(context: str, message: str, path: Optional[Path] = None) -> Path:
    return _emit(context, message, exc=None, path=path)


def log_exception(context: str, exc: BaseException, path: Optional[Path] = None) -> Path:
    return _emit(context, str(exc) or type(exc).__name__, exc=exc, path=path)
