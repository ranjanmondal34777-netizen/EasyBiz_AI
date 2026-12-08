from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re
from typing import Any, Dict, Optional

_request_id_ctx: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
_business_id_ctx: ContextVar[Optional[str]] = ContextVar("business_id", default=None)

_SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "credential",
    "private_key",
)

_SECRET_PATTERNS = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|AQ\.[0-9A-Za-z\-_.]{16,}|sk-[0-9A-Za-z\-_]{16,})\b"),
    re.compile(
        r"(?i)((?:password|secret|api_key|token)\s*[:=]\s*['\"]?)[^\s'\";,]+"
    ),
)


def set_log_context(
    *, request_id: Optional[str] = None, business_id: Optional[str] = None
) -> None:
    _request_id_ctx.set(request_id)
    _business_id_ctx.set(business_id)


def clear_log_context() -> None:
    _request_id_ctx.set(None)
    _business_id_ctx.set(None)


def get_request_id_context() -> Optional[str]:
    return _request_id_ctx.get()


def sanitize_string(text: str) -> str:
    """Redact inline tokens, API keys, and credential assignments from strings."""
    cleaned = text
    for pattern in _SECRET_PATTERNS:
        if pattern.groups:
            cleaned = pattern.sub(r"\1[REDACTED]", cleaned)
        else:
            cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def sanitize_sensitive_data(value: Any) -> Any:
    """Recursively mask secret values inside dicts, lists, and strings."""
    if isinstance(value, dict):
        sanitized: Dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if any(part in key_lower for part in _SENSITIVE_KEY_PARTS):
                sanitized[str(k)] = "[REDACTED]"
            else:
                sanitized[str(k)] = sanitize_sensitive_data(v)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [sanitize_sensitive_data(item) for item in value]
    if isinstance(value, str):
        return sanitize_string(value)
    return value


class JsonLogFormatter(logging.Formatter):
    """Structured JSON formatter with request/tenant correlation and secret scrubbing."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_string(record.getMessage()),
            "request_id": getattr(record, "request_id", None) or _request_id_ctx.get(),
        }
        business_id = getattr(record, "business_id", None) or _business_id_ctx.get()
        if business_id:
            payload["business_id"] = str(business_id)

        for field in ("method", "path", "status_code", "duration_ms", "client_ip"):
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = sanitize_sensitive_data(val)

        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = sanitize_string(self.formatException(record.exc_info))

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root and EasyBiz loggers to emit structured JSON logs to stdout."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(numeric_level)

    for noisy in ("uvicorn.access",):
        logging.getLogger(noisy).setLevel(logging.WARNING)
