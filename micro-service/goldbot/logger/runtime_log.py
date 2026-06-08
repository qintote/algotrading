"""Runtime logging setup — file + console handlers."""

import logging
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

GST = timezone(timedelta(hours=4))
_LOG_DIR = Path("logs")


def setup_logger(level: int = logging.INFO) -> None:
    """Configure the root logger with rotating file and console handlers.

    Call once at startup before any modules import logging.
    """
    _LOG_DIR.mkdir(exist_ok=True)

    today = datetime.now(tz=GST).strftime("%Y-%m-%d")
    log_file = _LOG_DIR / f"goldbot_{today}.log"

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    date_fmt = "%Y-%m-%d %H:%M:%S"

    # Root logger
    root = logging.getLogger()
    root.setLevel(level)

    # Avoid duplicate handlers if called multiple times
    if root.handlers:
        return

    formatter = logging.Formatter(fmt, datefmt=date_fmt)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root.addHandler(console_handler)

    # File handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    logging.info("Logger initialized — writing to %s", log_file)
