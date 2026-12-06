# Troubleshooting

## 1. "Authentication required (401)" or "redirected to login page"
- Your `LEETCODE_SESSION` or `csrftoken` expired.
- Sign in to `https://leetcode.com` in your browser, open DevTools (`F12`) -> Application -> Cookies, and copy fresh values for `LEETCODE_SESSION` and `csrftoken`.
- Update `.env` or run `python -m leetcode_archive auth --prompt`.

## 2. "Access forbidden (HTTP 403)" or "security/bot challenge"
- Ensure `csrftoken` matches the active `LEETCODE_SESSION` from the same browser session.
- If a Cloudflare/CAPTCHA challenge appears, open LeetCode in your normal browser, complete any verification there, and copy the updated cookies.

## 3. "Rate limited by LeetCode (HTTP 429)"
- The client automatically honors `Retry-After` and backs off exponentially.
- Increase pacing delay for large accounts:
  ```powershell
  python -m leetcode_archive export --delay 2.0
  ```

## 4. "Response schema changed" or GraphQL error
- LeetCode occasionally updates internal GraphQL field names.
- Run `python -m leetcode_archive check-api` to see which operation failed.
- Check `api/operations.py` and `docs/API_RESEARCH.md` to update the affected query/field mapping.

## 5. Interrupted export
- Press `Ctrl+C` safely; completed submissions and the current page checkpoint are preserved in SQLite.
- Resume from the last checkpoint with:
  ```powershell
  python -m leetcode_archive export --resume
  ```

## 6. PowerShell activation error (`Activate.ps1 cannot be loaded`)
If Windows execution policy blocks `.venv\Scripts\Activate.ps1`, run in PowerShell:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```
Or invoke Python directly without activating: `.\.venv\Scripts\python.exe -m leetcode_archive --help`.
