"""Local YouTube publishing recommendations with no paid API dependency."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


PREFERRED_SLOTS = {
    0: (18, 82, "A consistent weekday early-evening slot"),
    1: (18, 96, "A strong midweek early-evening benchmark"),
    2: (18, 90, "A midweek early-evening benchmark"),
    3: (18, 94, "A strong late-week early-evening benchmark"),
    4: (17, 86, "An earlier Friday slot before evening plans"),
    5: (11, 84, "A weekend late-morning benchmark"),
    6: (11, 91, "A strong weekend late-morning benchmark"),
}


def _humanize(value: str) -> str:
    text = Path(value).stem
    text = re.sub(r"[_-]+", " ", text)
    text = re.sub(r"\b(?:video|final|output|rendered|shorts?)\b", " ", text, flags=re.I)
    text = re.sub(r"\b[0-9a-f]{10,}\b", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" .-_")
    return text


def _topic_for_video(video: Dict[str, Any]) -> str:
    filename_topic = _humanize(video.get("filename", ""))
    folder_topic = _humanize(video.get("source_folder", ""))
    generic = {"", "ready", "result", "reddit", "imported"}
    if filename_topic.lower() not in generic:
        return filename_topic
    if folder_topic.lower() not in generic:
        return folder_topic
    return "Reddit Story"


def _title_case_topic(topic: str) -> str:
    return " ".join(word if word.isupper() else word.capitalize() for word in topic.split())


def generate_metadata(video: Dict[str, Any]) -> Dict[str, Any]:
    """Generate accurate, editable metadata from library information."""
    topic = _title_case_topic(_topic_for_video(video))
    folder = _humanize(video.get("source_folder", ""))
    subreddit = folder if folder and folder.lower() not in {"imported", "reddit"} else "Reddit"

    title = f"{topic} — A Reddit Story Worth Hearing"
    if len(title) > 70:
        title = f"{topic[:52].rstrip()} — Reddit Story"
    title = title[:100].rstrip()

    primary_phrase = f"{topic} Reddit story"
    description = (
        f"{primary_phrase}: a narrated story from {subreddit}.\n\n"
        "Watch to the end, then tell us what you would have done in the comments. "
        "If you enjoy real stories, dilemmas, and surprising answers from Reddit, "
        "subscribe for more narrated stories.\n\n"
        "#RedditStories #Storytime #Reddit"
    )

    raw_tags = [
        topic.lower(),
        subreddit.lower(),
        "reddit stories",
        "reddit story",
        "storytime",
        "narrated reddit",
        "reddit narration",
        "viral stories",
        "real stories",
    ]
    tags = []
    for tag in raw_tags:
        cleaned = re.sub(r"[^a-z0-9 ]+", "", tag.lower()).strip()
        if cleaned and cleaned not in tags:
            tags.append(cleaned)

    return {
        "title": title,
        "description": description,
        "tags": tags[:12],
        "primary_keyword": primary_phrase,
    }


def score_metadata(title: str, description: str, tags: List[str], primary_keyword: str) -> Dict[str, Any]:
    """Return an explainable SEO-readiness score, not a ranking prediction."""
    title_lower = title.lower()
    keyword_words = [word for word in primary_keyword.lower().split() if len(word) > 3]
    checks = [
        (35 <= len(title) <= 70, 20, "Title is concise (35–70 characters)"),
        (bool(keyword_words) and keyword_words[0] in title_lower[:45], 15, "Main topic appears near the start"),
        (title.upper() != title or not any(char.isalpha() for char in title), 5, "Title avoids excessive capitals"),
        (len(description) >= 150, 15, "Description gives YouTube useful context"),
        (any(word in description.lower()[:200] for word in keyword_words), 10, "Topic is reinforced early in the description"),
        ("subscribe" in description.lower() or "comment" in description.lower(), 5, "Description includes a natural viewer action"),
        (2 <= description.count("#") <= 3, 5, "Uses a focused set of hashtags"),
        (5 <= len(tags) <= 12, 10, "Uses focused supporting tags"),
        (len(",".join(tags)) <= 500, 5, "Tags fit YouTube's character budget"),
        (len(tags) == len(set(tag.lower() for tag in tags)), 5, "Tags are unique"),
    ]
    return {
        "score": sum(points for passed, points, _ in checks if passed),
        "checks": [{"label": label, "passed": passed} for passed, _, label in checks],
    }


def recommend_schedule(
    count: int,
    timezone_name: str,
    history: Iterable[Dict[str, Any]] = (),
    now: datetime | None = None,
) -> Dict[str, Any]:
    """Pick collision-free upcoming benchmark slots in the requested timezone."""
    try:
        local_zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        local_zone = timezone.utc
        timezone_name = "UTC"

    local_now = (now or datetime.now(timezone.utc)).astimezone(local_zone)
    youtube_history = [entry for entry in history if entry.get("platform") == "youtube"]
    existing_times = []
    for entry in youtube_history:
        raw_time = entry.get("scheduled_time") or entry.get("completed_time")
        try:
            parsed = datetime.fromisoformat(str(raw_time).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=local_zone)
            existing_times.append(parsed.astimezone(local_zone))
        except (TypeError, ValueError):
            continue

    candidates = []
    for day_offset in range(15):
        day = local_now.date() + timedelta(days=day_offset)
        hour, base_score, reason = PREFERRED_SLOTS[day.weekday()]
        candidate = datetime(day.year, day.month, day.day, hour, 0, tzinfo=local_zone)
        if candidate <= local_now + timedelta(hours=2):
            continue
        collisions = sum(abs((candidate - prior).total_seconds()) < 5400 for prior in existing_times)
        consistency = sum(
            prior.weekday() == candidate.weekday() and abs(prior.hour - candidate.hour) <= 1
            for prior in existing_times
        )
        score = max(50, min(99, base_score + min(consistency * 2, 6) - collisions * 15))
        candidates.append({
            "scheduled_time": candidate.isoformat(),
            "score": score,
            "label": candidate.strftime("%A at %H:%M"),
            "reason": reason + ("; reinforced by your publishing consistency" if consistency else ""),
        })

    candidates.sort(key=lambda item: (-item["score"], item["scheduled_time"]))
    plan = sorted(candidates[:max(count, 3)], key=lambda item: item["scheduled_time"])
    return {
        "timezone": timezone_name,
        "source": "history_and_benchmark" if existing_times else "starter_benchmark",
        "history_count": len(existing_times),
        "candidates": candidates[:3],
        "plan": plan[:count],
        "note": (
            "Timing can help early viewership, but it does not guarantee long-term performance. "
            "Replace this benchmark with the channel's YouTube Studio audience heatmap when available."
        ),
    }
