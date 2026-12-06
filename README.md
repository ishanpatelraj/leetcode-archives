# leetcode-archive

A local-first Python tool and simple web dashboard to authenticate as your own LeetCode user and export all of your accessible submission history, source code, and problem metadata into a clean local archive.

## Features
- Exports **all accessible submissions** (Accepted, Wrong Answer, TLE, Runtime Error, Compilation Error, etc.) — never overwrites older attempts.
- Saves each submission's source code in its own file under `Problems/<ID>-<Title>/submissions/<submission_id>.<ext>`.
- Stores all records in **SQLite** (`Database/leetcode_archive.sqlite3`) and exports `submissions.json`, `submissions.csv`, `problems.json`, and `export_manifest.json`.
- Supports **filtered exports** (`--accepted-only`, `--language`, `--status`, `--limit`, `--question-slug`).
- Supports **checkpoint/resume** (`--resume`) and **incremental sync** (`sync`).
- Generates local Markdown & CSV revision reports (`Reports/README.md`, `Reports/statistics.md`, `Reports/topic_wise_progress.csv`).
- Includes a **simple local web dashboard** (`python -m leetcode_archive web`) to browse submissions, filter by status/language/difficulty, inspect source code, and run syncs.
- Keeps problem statements out of exports by default (only saves title, slug, URL, difficulty, and tags).

## Quick Start (Step-by-Step)

1. **Open PowerShell in the project folder and activate the virtual environment**
   ```powershell
   cd F:\WebDev\leetcode-exporter
   .\.venv\Scripts\Activate.ps1
   ```
   *(If `.venv` does not exist yet, follow [Windows 11 Setup](#windows-11-setup-powershell) below first.)*

2. **Configure your LeetCode cookies (choose one option)**
   - **Option A (`.env` file)**:
     ```powershell
     Copy-Item .env.example .env
     ```
     Open `.env` and replace the placeholder values with your `LEETCODE_SESSION` and `csrftoken` from browser DevTools (`F12` -> `Application` -> `Cookies` -> `https://leetcode.com`).
   - **Option B (Interactive hidden prompt)**:
     ```powershell
     python -m leetcode_archive auth --prompt
     ```

3. **Verify API connectivity**
   ```powershell
   python -m leetcode_archive check-api
   ```

4. **Run a small test export (recommended first run)**
   ```powershell
   python -m leetcode_archive export --limit 10
   ```

5. **Run full export (or incremental sync later)**
   ```powershell
   python -m leetcode_archive export
   python -m leetcode_archive sync
   ```

6. **View stats in terminal or open the web dashboard**
   ```powershell
   python -m leetcode_archive stats
   python -m leetcode_archive web
   ```
   The web UI opens at `http://127.0.0.1:8765` (press `Ctrl+C` in PowerShell to stop it).

## Requirements
- Windows 11 (or Windows/macOS/Linux)
- PowerShell
- Python 3.11+ (tested on Python 3.13.5)

## Windows 11 Setup (PowerShell)

```powershell
cd F:\WebDev\leetcode-exporter
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Verify the CLI works:

```powershell
python -m leetcode_archive --help
```

## Authentication Setup (Secure Local Cookies)

LeetCode does not offer official personal API keys for exporting submissions, so `leetcode-archive` uses your browser's `LEETCODE_SESSION` and `csrftoken` cookies locally.

1. Log in to [https://leetcode.com](https://leetcode.com) in your browser.
2. Open Developer Tools (`F12`) -> **Application** -> **Cookies** -> `https://leetcode.com`.
3. Copy `LEETCODE_SESSION` and `csrftoken`.
4. Either run interactive hidden input:
   ```powershell
   python -m leetcode_archive auth
   ```
   Or copy `.env.example` to `.env` (already excluded by `.gitignore`) and fill in your values locally.

> Never commit `.env`, cookies, or generated exports to Git. Never pass cookies as command-line arguments.

## Usage

### 1. Check API connectivity and schema compatibility
```powershell
python -m leetcode_archive check-api
```

### 2. Run a small test export first
```powershell
python -m leetcode_archive export --limit 10
```

### 3. Export all accessible submissions
```powershell
python -m leetcode_archive export
```

Specify a custom folder:
```powershell
python -m leetcode_archive export --output "F:\LeetCode\My-LeetCode-Archive"
```

### 4. Filter by status or language
```powershell
python -m leetcode_archive export --accepted-only
python -m leetcode_archive export --language cpp
python -m leetcode_archive export --status "Wrong Answer"
```

### 5. Resume an interrupted export
```powershell
python -m leetcode_archive export --resume
```

### 6. Incremental sync (new submissions only)
```powershell
python -m leetcode_archive sync
```

### 7. View statistics locally (offline)
```powershell
python -m leetcode_archive stats
```

### 8. Launch the simple web dashboard
```powershell
python -m leetcode_archive web
```
Then open `http://127.0.0.1:8765` in your browser (or it opens automatically).

## Output Directory Structure

```text
My-LeetCode-Archive/
├── Problems/
│   └── 0001-Two-Sum/
│       ├── problem.json
│       └── submissions/
│           ├── 123456789.cpp
│           └── 123456790.py
├── Database/
│   ├── leetcode_archive.sqlite3
│   ├── submissions.json
│   ├── submissions.csv
│   ├── problems.json
│   └── export_manifest.json
├── Reports/
│   ├── README.md
│   ├── statistics.md
│   └── topic_wise_progress.csv
└── Logs/
    └── export.log
```

## API History & Limitations
- Only your own authenticated account's accessible submissions are exported.
- LeetCode enforces rate limits on rapid requests; the client spaces requests out conservatively (`1.2s` default, configurable via `--delay`) and honors `Retry-After`.
- If a submission's source code is unavailable from LeetCode (`submissionDetails` returns `null`), the submission metadata is still preserved with `source_code_status = "missing"`.
- See [docs/API_RESEARCH.md](docs/API_RESEARCH.md) for verified endpoint notes and limitations.

## Security & Privacy
- Credentials stay in memory during execution (or your local `.env` if you choose to use one).
- Logs and sanitized error previews redact `LEETCODE_SESSION`, `csrftoken`, and cookie headers.
- Zero telemetry or external uploads.
- See [docs/SECURITY.md](docs/SECURITY.md) for details.

## Running Tests

```powershell
python -m pytest
```

## Troubleshooting
See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for common cookie, rate-limit, and schema issues.
