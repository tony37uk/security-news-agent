"""Tests for feed parsing — exercises pure functions, no network."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src import feeds
from src.feeds import Story


def test_dedupe_key_normalises_url():
    s1 = Story("t", "https://Example.com/a/", "", datetime.now(timezone.utc), "src")
    s2 = Story("t", "https://example.com/a", "", datetime.now(timezone.utc), "src")
    assert s1.dedupe_key() == s2.dedupe_key()


def _make_story(hours_ago: float, url: str = "https://example.com/x") -> Story:
    return Story(
        title="t",
        link=url,
        summary="",
        published=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        source="src",
    )


def test_fetch_recent_filters_by_lookback():
    fresh = _make_story(2, "https://example.com/fresh")
    stale = _make_story(48, "https://example.com/stale")

    with patch.object(feeds, "fetch_feed", return_value=[fresh, stale]):
        result = feeds.fetch_recent_stories(
            feeds=[{"name": "x", "url": "http://x"}],
            lookback_hours=24,
            max_stories=10,
        )
    assert len(result) == 1
    assert result[0].link == "https://example.com/fresh"


def test_fetch_recent_dedupes_across_feeds():
    a = _make_story(1, "https://example.com/same")
    b = _make_story(2, "https://example.com/same")  # different feed, same URL
    feed_calls = iter([[a], [b]])

    with patch.object(feeds, "fetch_feed", side_effect=lambda n, u: next(feed_calls)):
        result = feeds.fetch_recent_stories(
            feeds=[
                {"name": "feed1", "url": "http://1"},
                {"name": "feed2", "url": "http://2"},
            ],
            lookback_hours=24,
            max_stories=10,
        )
    assert len(result) == 1


def test_fetch_recent_caps_max_stories():
    stories = [_make_story(1, f"https://example.com/{i}") for i in range(20)]
    with patch.object(feeds, "fetch_feed", return_value=stories):
        result = feeds.fetch_recent_stories(
            feeds=[{"name": "x", "url": "http://x"}],
            lookback_hours=24,
            max_stories=5,
        )
    assert len(result) == 5


def test_fetch_recent_sorts_newest_first():
    older = _make_story(5, "https://example.com/older")
    newer = _make_story(1, "https://example.com/newer")
    with patch.object(feeds, "fetch_feed", return_value=[older, newer]):
        result = feeds.fetch_recent_stories(
            feeds=[{"name": "x", "url": "http://x"}],
            lookback_hours=24,
            max_stories=10,
        )
    assert result[0].link == "https://example.com/newer"
    assert result[1].link == "https://example.com/older"
