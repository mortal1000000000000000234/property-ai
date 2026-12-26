"""只记录白名单内的运行信息，不记录请求正文、模型回复或密钥。"""

import json
import logging
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler

from app.config import ROOT, Settings

logger = logging.getLogger("property_ai")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for field in ("request_id", "method", "route", "status", "elapsed_ms", "model", "code"):
            if hasattr(record, field):
                data[field] = getattr(record, field)
        return json.dumps(data, ensure_ascii=False)


def configure(settings: Settings) -> None:
    logger.propagate = False
    logger.setLevel(settings.log_level)
    close_handlers()
    logger.addHandler(logging.StreamHandler())
    if settings.log_to_file:
        directory = ROOT / "logs"
        directory.mkdir(exist_ok=True)
        logger.addHandler(
            RotatingFileHandler(
                directory / "app.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
            )
        )
    for handler in logger.handlers:
        handler.setFormatter(JsonFormatter())


def close_handlers() -> None:
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
