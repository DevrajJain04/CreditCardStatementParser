import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logging(level: int = logging.DEBUG, log_dir: str = "logs", filename: str = "app.log") -> None:
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, filename)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(log_path, maxBytes=5 * 1024 * 1024, backupCount=5)
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)

    # Configure root logger
    logging.basicConfig(level=level, handlers=[file_handler, console_handler], force=True)

    logging.getLogger(__name__).debug("Logging configured: path=%s level=%s", log_path, logging.getLevelName(level))
