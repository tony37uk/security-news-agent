"""Tests for digest rendering."""
from datetime import datetime, timezone

from src import digest
from src.feeds import Story


def _story(title="Critical RCE in Foo", offset_min=10):
    return Story(
        title=title,
        link="https://example.com/article",
        summary="A <b>critical</b> remote code execution flaw was disclosed.",
        published=datetime.now(timezone.utc),
        source="Test Source",
    )


def test_subject_includes_count():
    stories = [_story(), _story("Another one")]
    subject = digest.render_subject(stories, "[Test]", "UTC")
    assert "[Test]" in subject
    assert "2 stories" in subject


def test_subject_singular_for_one_story():
    subject = digest.render_subject([_story()], "[Test]", "UTC")
    assert "1 story" in subject


def test_text_renders_all_stories():
    stories = [_story("First"), _story("Second")]
    text = digest.render_text(stories, "UTC", 24)
    assert "First" in text
    assert "Second" in text
    assert "Test Source" in text
    # HTML tags from summary should be stripped.
    assert "<b>" not in text


def test_text_handles_empty():
    text = digest.render_text([], "UTC", 24)
    assert "No new stories" in text


def test_html_escapes_titles():
    story = _story(title="<script>alert(1)</script>")
    html_out = digest.render_html([story], "UTC", 24)
    assert "<script>alert(1)</script>" not in html_out
    assert "&lt;script&gt;" in html_out


def test_html_includes_link():
    html_out = digest.render_html([_story()], "UTC", 24)
    assert 'href="https://example.com/article"' in html_out
