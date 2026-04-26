"""Fetch and parse RSS/Atom feeds for recent security stories."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable

import feedparser
import requests

logger = logging.getLogger(__name__)

# A polite user agent so feeds don't block us.
USER_AGENT = (
    "SecurityNewsAgent/1.0 (+https://github.com/yourusername/security-news-agent)"
)
REQUEST_TIMEOUT = 15  # seconds


@dataclass
class Story:
    """A single news story pulled from a feed."""
    title: str
    link: str
    summary: str
    published: datetime
    source: str
    tags: list[str] = field(default_factory=list)

    def dedupe_key(self) -> str:
        """Key used to detect duplicates across feeds."""
        return self.link.strip().lower().rstrip("/")


def _parse_published(entry) -> datetime | None:
    """Extract a timezone-aware datetime from a feedparser entry."""
    for attr in ("published_parsed", "updated_parsed", "created_parsed"):
        struct = getattr(entry, attr, None)
        if struct:
            try:
                return datetime(*struct[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue
    return None


def _extract_tags(entry) -> list[str]:
    raw_tags = getattr(entry, "tags", []) or []
    return [t.get("term", "").strip() for t in raw_tags if t.get("term")]


def fetch_feed(name: str, url: str) -> list[Story]:
    """Fetch a single feed and return parsed Story objects."""
    logger.info("Fetching feed: %s (%s)", name, url)
    try:
        resp = requests.get(
            url,
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": USER_AGENT},
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        logger.warning("Failed to fetch %s: %s", name, exc)
        return []

    parsed = feedparser.parse(resp.content)
    stories: list[Story] = []
    for entry in parsed.entries:
        published = _parse_published(entry)
        if not published:
            # Skip entries without a usable date — we can't filter by recency.
            continue
        title = (getattr(entry, "title", "") or "").strip()
        link = (getattr(entry, "link", "") or "").strip()
        summary = (getattr(entry, "summary", "") or "").strip()
        if not title or not link:
            continue
        stories.append(
            Story(
                title=title,
                link=link,
                summary=summary,
                published=published,
                source=name,
                tags=_extract_tags(entry),
            )
        )
    logger.info("  -> %d entries from %s", len(stories), name)
    return stories


def fetch_recent_stories(
    feeds: Iterable[dict],
    lookback_hours: int,
    max_stories: int,
) -> list[Story]:
    """Fetch all configured feeds and return recent, deduplicated stories.

    Stories are filtered to those published within the lookback window, then
    deduplicated by URL, then sorted newest-first and capped at max_stories.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    seen: dict[str, Story] = {}

    for feed in feeds:
        for story in fetch_feed(feed["name"], feed["url"]):
            if story.published < cutoff:
                continue
            key = story.dedupe_key()
            # Keep the earliest occurrence (first source seen wins).
            if key not in seen:
                seen[key] = story

    stories = sorted(seen.values(), key=lambda s: s.published, reverse=True)
    return stories[:max_stories]
