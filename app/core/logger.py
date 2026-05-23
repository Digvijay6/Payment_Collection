from __future__ import annotations

import logging
import re

from app.core.config import get_settings


class SensitiveDataFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = redact_sensitive(message)
        record.args = ()
        return True


def redact_sensitive(value: str) -> str:
    value = re.sub(r"\b\d{13,19}\b", "[REDACTED_CARD]", value)
    value = re.sub(r"\b\d{3,4}\b", "[REDACTED_CODE]", value)
    return value


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.addFilter(SensitiveDataFilter())
        formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(get_settings().log_level)
    logger.propagate = False
    return logger
