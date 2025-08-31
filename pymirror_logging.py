import logging
import logging.handlers
import os
import sys
from pathlib import Path

def setup_logging(log_dir: str = "logs", level: str | None = None) -> logging.Logger:
    level_name = (os.getenv("PYMIRROR_LOG_LEVEL") or level or "INFO").upper()
    level_value = getattr(logging, level_name, logging.INFO)

    root_dir = Path(__file__).resolve().parent
    log_path = (root_dir / log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    logfile = log_path / "pymirror.log"

    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")

    logger = logging.getLogger()
    logger.setLevel(level_value)

    has_file = any(isinstance(h, logging.handlers.RotatingFileHandler) for h in logger.handlers)
    if not has_file:
        fh = logging.handlers.RotatingFileHandler(
            logfile, maxBytes=2_000_000, backupCount=5, encoding="utf-8"
        )
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)

    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    app_logger = logging.getLogger("pymirror")
    app_logger.debug("Logging initialized at level %s; logfile=%s", level_name, logfile)
    return app_logger

def log_exception(logger: logging.Logger, msg: str):
    logger.exception(msg)