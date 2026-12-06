from dataclasses import dataclass
from getpass import getpass
from pathlib import Path
import os

from leetcode_archive.config import load_dotenv


BROWSER_REFRESH_GUIDE = (
    "To refresh your cookies locally:\n"
    "1. Sign in to https://leetcode.com in your browser.\n"
    "2. Open Developer Tools (F12) -> Application -> Cookies -> https://leetcode.com.\n"
    "3. Copy LEETCODE_SESSION and csrftoken.\n"
    "4. Provide them via environment variables, local .env, or the secure prompt."
)


@dataclass(frozen=True)
class Credentials:
    session_cookie: str
    csrf_token: str

    def __repr__(self) -> str:
        return "Credentials(session_cookie='[REDACTED]', csrf_token='[REDACTED]')"

    def as_cookies(self) -> dict[str, str]:
        return {
            "LEETCODE_SESSION": self.session_cookie,
            "csrftoken": self.csrf_token,
        }

    def secret_values(self) -> list[str]:
        return [v for v in (self.session_cookie, self.csrf_token) if v]


class AuthenticationManager:
    def __init__(self, env_file: Path | None = None) -> None:
        self.env_file = env_file or Path(".env")
        self._credentials: Credentials | None = None

    def set_credentials(self, session_cookie: str, csrf_token: str) -> Credentials:
        session = (session_cookie or "").strip()
        csrf = (csrf_token or "").strip()
        if not session:
            raise ValueError("LEETCODE_SESSION cookie is required and cannot be empty.")
        if not csrf:
            raise ValueError("csrftoken cookie is required and cannot be empty.")
        self._credentials = Credentials(session_cookie=session, csrf_token=csrf)
        return self._credentials

    def load_from_env(self) -> Credentials | None:
        env_values = load_dotenv(self.env_file)
        session = (os.environ.get("LEETCODE_SESSION") or env_values.get("LEETCODE_SESSION") or "").strip()
        csrf = (
            os.environ.get("LEETCODE_CSRF_TOKEN")
            or os.environ.get("csrftoken")
            or env_values.get("LEETCODE_CSRF_TOKEN")
            or env_values.get("csrftoken")
            or ""
        ).strip()

        placeholders = {"your_leetcode_session_cookie_here", "your_csrftoken_cookie_here"}
        if session in placeholders or csrf in placeholders:
            return None

        if session and csrf:
            return self.set_credentials(session, csrf)
        if session and not csrf:
            raise ValueError("LEETCODE_SESSION was provided, but LEETCODE_CSRF_TOKEN / csrftoken is missing.")
        if csrf and not session:
            raise ValueError("LEETCODE_CSRF_TOKEN was provided, but LEETCODE_SESSION is missing.")
        return None

    def prompt_credentials(self) -> Credentials:
        print("Enter your LeetCode browser cookies (input is hidden):")
        session = getpass("LEETCODE_SESSION: ")
        csrf = getpass("csrftoken: ")
        return self.set_credentials(session, csrf)

    def resolve_credentials(self, allow_prompt: bool = True) -> Credentials:
        if self._credentials is not None:
            return self._credentials
        loaded = self.load_from_env()
        if loaded is not None:
            return loaded
        if allow_prompt:
            return self.prompt_credentials()
        raise ValueError(
            "Missing LeetCode credentials. Set LEETCODE_SESSION and LEETCODE_CSRF_TOKEN "
            "or run `python -m leetcode_archive auth`.\n" + BROWSER_REFRESH_GUIDE
        )

    def clear(self) -> None:
        self._credentials = None
