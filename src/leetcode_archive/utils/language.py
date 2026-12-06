LANGUAGE_EXTENSIONS: dict[str, str] = {
    "cpp": ".cpp",
    "c++": ".cpp",
    "python": ".py",
    "python3": ".py",
    "py": ".py",
    "java": ".java",
    "javascript": ".js",
    "js": ".js",
    "typescript": ".ts",
    "ts": ".ts",
    "c": ".c",
    "csharp": ".cs",
    "c#": ".cs",
    "golang": ".go",
    "go": ".go",
    "rust": ".rs",
    "kotlin": ".kt",
    "swift": ".swift",
    "ruby": ".rb",
    "php": ".php",
    "scala": ".scala",
    "mysql": ".sql",
    "mssql": ".sql",
    "oraclesql": ".sql",
    "postgresql": ".sql",
    "bash": ".sh",
    "shell": ".sh",
    "racket": ".rkt",
    "erlang": ".erl",
    "elixir": ".ex",
    "dart": ".dart",
}

LANGUAGE_DISPLAY_NAMES: dict[str, str] = {
    "cpp": "C++",
    "python": "Python",
    "python3": "Python3",
    "java": "Java",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "c": "C",
    "csharp": "C#",
    "golang": "Go",
    "rust": "Rust",
    "kotlin": "Kotlin",
    "swift": "Swift",
    "ruby": "Ruby",
    "php": "PHP",
    "scala": "Scala",
    "mysql": "MySQL",
    "postgresql": "PostgreSQL",
    "bash": "Bash",
    "dart": "Dart",
}


def normalize_language_slug(raw_lang: str | None) -> str:
    if not raw_lang:
        return "unknown"
    cleaned = raw_lang.strip().lower()
    aliases = {
        "c++": "cpp",
        "c#": "csharp",
        "go": "golang",
        "py": "python",
        "js": "javascript",
        "ts": "typescript",
    }
    return aliases.get(cleaned, cleaned)


def get_language_extension(language_slug: str | None, language_name: str | None = None) -> str:
    for candidate in (language_slug, language_name):
        if not candidate:
            continue
        key = candidate.strip().lower()
        if key in LANGUAGE_EXTENSIONS:
            return LANGUAGE_EXTENSIONS[key]
        normalized = normalize_language_slug(key)
        if normalized in LANGUAGE_EXTENSIONS:
            return LANGUAGE_EXTENSIONS[normalized]
    return ".txt"


def format_language_name(language_slug: str | None, verbose_name: str | None = None) -> str:
    if verbose_name and verbose_name.strip():
        return verbose_name.strip()
    slug = normalize_language_slug(language_slug)
    return LANGUAGE_DISPLAY_NAMES.get(slug, language_slug or "Unknown")
