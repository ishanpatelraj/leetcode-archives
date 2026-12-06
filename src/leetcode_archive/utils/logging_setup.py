import logging
from pathlib import Path
import re


SECRET_PATTERNS = [
    re.compile(r"(LEETCODE_SESSION\s*[=:]\s*)([^\s;,'\"]+)", re.IGNORECASE),
    re.compile(r"(csrftoken\s*[=:]\s*)([^\s;,'\"]+)", re.IGNORECASE),
    re.compile(r"(x-csrftoken\s*[=:]\s*)([^\s;,'\"]+)", re.IGNORECASE),
    re.compile(r"(Cookie\s*[=:]\s*)([^\r\n]+)", re.IGNORECASE),
]


def redact_secrets(text: str, extra_secrets: list[str] | None = None) -> str:
    masked = text
    for pattern in SECRET_PATTERNS:
        masked = pattern.sub(r"\1[REDACTED]", masked)
    if extra_secrets:
        for secret in extra_secrets:
            if secret and len(secret) >= 4:
                masked = masked.replace(secret, "[REDACTED]")
    return masked


class RedactingFilter(logging.Filter):
    def __init__(self, secrets: list[str] | None = None) -> None:
        super().__init__()
        self.secrets = secrets or []

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg, self.secrets)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(a, self.secrets) if isinstance(a, str) else a
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v, self.secrets) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def setup_logging(log_file: Path | None = None, secrets: list[str] | None = None, verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("leetcode_archive")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    redactor = RedactingFilter(secrets)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbose else logging.WARNING)
    console.setFormatter(formatter)
    console.addFilter(redactor)
    logger.addHandler(console)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(redactor)
        logger.addHandler(file_handler)

    return logger
