from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

SENSITIVE_KEYS = {
    "password", "password_hash", "token", "access_token", "refresh_token",
    "authorization", "embedding", "encrypted_embedding", "frames",
    "image", "image_base64", "biometric", "secret", "api_key",
}
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE)


def redact_value(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if k.lower() in SENSITIVE_KEYS else redact_value(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_value(i) for i in obj]
    if isinstance(obj, str):
        return _BEARER_RE.sub("Bearer [REDACTED]", obj)
    return obj


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _BEARER_RE.sub("Bearer [REDACTED]", record.getMessage()),
        }
        if hasattr(record, "request_id"):
            payload["request_id"] = record.request_id
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            payload.update(redact_value(record.extra_fields))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
