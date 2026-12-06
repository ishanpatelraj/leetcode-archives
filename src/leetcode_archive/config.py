from dataclasses import dataclass
from pathlib import Path
import os


def load_dotenv(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


@dataclass
class AppConfig:
    base_url: str = "https://leetcode.com"
    archive_dir: Path = Path("My-LeetCode-Archive")
    request_delay: float = 1.2
    timeout_seconds: float = 20.0
    max_retries: int = 3
    page_size: int = 20
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )

    @classmethod
    def from_env(cls, output_dir: str | Path | None = None, env_file: Path | None = None) -> "AppConfig":
        env_values = load_dotenv(env_file or Path(".env"))

        def get_val(name: str, default: str | None = None) -> str | None:
            return os.environ.get(name) or env_values.get(name) or default

        raw_dir = str(output_dir) if output_dir else get_val("LEETCODE_ARCHIVE_DIR", "My-LeetCode-Archive")
        return cls(
            base_url=(get_val("LEETCODE_BASE_URL", "https://leetcode.com") or "https://leetcode.com").rstrip("/"),
            archive_dir=Path(raw_dir or "My-LeetCode-Archive"),
            request_delay=float(get_val("LEETCODE_REQUEST_DELAY", "1.2") or "1.2"),
            timeout_seconds=float(get_val("LEETCODE_TIMEOUT", "20.0") or "20.0"),
            max_retries=int(get_val("LEETCODE_MAX_RETRIES", "3") or "3"),
            page_size=int(get_val("LEETCODE_PAGE_SIZE", "20") or "20"),
        )
