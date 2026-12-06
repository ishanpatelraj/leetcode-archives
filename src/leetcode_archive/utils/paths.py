import json
import os
from pathlib import Path
import re
import tempfile


INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MULTI_DASH = re.compile(r"[-\s]+")


def safe_name(value: str, fallback: str = "item", max_length: int = 80) -> str:
    cleaned = INVALID_CHARS.sub("", value or "").strip()
    cleaned = MULTI_DASH.sub("-", cleaned).strip(".-")
    if not cleaned:
        return fallback
    return cleaned[:max_length].rstrip(".-") or fallback


def problem_folder_name(problem_id: str | None, title: str | None, title_slug: str) -> str:
    label = safe_name(title or title_slug, fallback=safe_name(title_slug, "problem"))
    if problem_id and str(problem_id).strip().isdigit():
        prefix = str(problem_id).strip().zfill(4)
        return f"{prefix}-{label}"
    return label


def atomic_write_text(path: Path, content: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".part")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\n") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def atomic_write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    atomic_write_text(path, text)
