# Security & Privacy Policy

## Credential Handling
- `LEETCODE_SESSION` and `csrftoken` are never accepted as CLI flags (which could appear in shell history or process listings).
- Interactive prompts use Python's `getpass`, so cookies are never echoed to the terminal.
- `Credentials.__repr__` always outputs `[REDACTED]`.
- `utils/logging_setup.py` applies a `RedactingFilter` to every log handler and error diagnostic so cookie strings and raw token values are replaced with `[REDACTED]`.

## Local-First Storage
- All exported source code, SQLite databases, JSON/CSV datasets, and logs stay strictly on your local machine.
- No telemetry, analytics, or third-party uploads exist in the codebase.
- `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), `*.sqlite3`, `*.log`, `exports/*`, and `My-LeetCode-Archive/`.

## Web UI Security
- The optional local dashboard binds to `127.0.0.1` by default.
- If you paste cookies into the dashboard's Sync modal, inputs use `type="password"`, are cleared immediately on submit, held in memory only for that job, and never written to disk or returned by any API endpoint.

## Anti-Bot & Platform Boundaries
- `leetcode-archive` only accesses your own authenticated account data via standard browser session cookies.
- If LeetCode returns a Cloudflare/CAPTCHA challenge (`403` or challenge HTML), the client stops immediately and asks you to refresh your session in your own browser. It does not attempt to bypass security controls.
