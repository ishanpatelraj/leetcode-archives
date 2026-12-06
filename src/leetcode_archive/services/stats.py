from collections import Counter, defaultdict
from typing import Any

from leetcode_archive.storage.database import ArchiveDatabase


def compute_archive_stats(db: ArchiveDatabase) -> dict[str, Any]:
    submissions = db.list_submissions()
    problems = db.list_problems()
    latest_run = db.get_latest_run()

    status_counts: Counter[str] = Counter()
    language_counts: Counter[str] = Counter()
    month_counts: Counter[str] = Counter()
    attempts_by_slug: dict[str, list] = defaultdict(list)

    missing_code = 0
    incomplete_meta = 0

    for sub in submissions:
        status_counts[sub.status] += 1
        language_counts[sub.language] += 1
        if sub.submitted_at and len(sub.submitted_at) >= 7:
            month_counts[sub.submitted_at[:7]] += 1
        else:
            month_counts["Unknown"] += 1
        attempts_by_slug[sub.title_slug].append(sub)
        if sub.source_code_status != "available":
            missing_code += 1
        if not sub.problem_id or not sub.difficulty or not sub.tags:
            incomplete_meta += 1

    problem_map = {p.title_slug: p for p in problems}
    difficulty_counts: Counter[str] = Counter()
    for slug, subs in attempts_by_slug.items():
        problem = problem_map.get(slug)
        diff = (problem.difficulty if problem and problem.difficulty else subs[0].difficulty) or "Unknown"
        difficulty_counts[diff] += 1

    topic_subs: Counter[str] = Counter()
    topic_problems: dict[str, set[str]] = defaultdict(set)
    topic_accepted: dict[str, set[str]] = defaultdict(set)

    for sub in submissions:
        problem = problem_map.get(sub.title_slug)
        tags = problem.tags if problem and problem.tags else sub.tags
        for tag in tags:
            topic_subs[tag] += 1
            topic_problems[tag].add(sub.title_slug)
            if sub.status.lower() == "accepted":
                topic_accepted[tag].add(sub.title_slug)

    by_topic = [
        {
            "topic": tag,
            "submissions": count,
            "problems": len(topic_problems[tag]),
            "accepted_problems": len(topic_accepted[tag]),
        }
        for tag, count in topic_subs.most_common()
    ]

    multiple_attempts = []
    without_accepted = []
    for slug, subs in attempts_by_slug.items():
        title = subs[0].title
        if len(subs) > 1:
            multiple_attempts.append({"title": title, "title_slug": slug, "attempts": len(subs)})
        if not any(s.status.lower() == "accepted" for s in subs):
            without_accepted.append({"title": title, "title_slug": slug, "attempts": len(subs)})

    multiple_attempts.sort(key=lambda x: x["attempts"], reverse=True)
    without_accepted.sort(key=lambda x: x["title"])

    if latest_run is None:
        completeness = "No export recorded yet"
    elif latest_run.completed:
        completeness = latest_run.completeness_note
    else:
        completeness = f"Partial / Interrupted ({latest_run.completeness_note})"

    return {
        "completeness_status": completeness,
        "total_problems": len(attempts_by_slug) or len(problems),
        "total_submissions": len(submissions),
        "accepted_count": status_counts.get("Accepted", 0),
        "by_status": dict(status_counts.most_common()),
        "by_difficulty": dict(difficulty_counts),
        "by_language": dict(language_counts.most_common()),
        "by_month": dict(sorted(month_counts.items(), reverse=True)),
        "by_topic": by_topic,
        "multiple_attempts": multiple_attempts,
        "problems_without_accepted": without_accepted,
        "recent_submissions": [s.to_dict(include_source=False) for s in submissions[:15]],
        "missing_source_code_count": missing_code,
        "incomplete_metadata_count": incomplete_meta,
    }
