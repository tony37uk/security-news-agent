"""Tests for subscriber management."""
import json

import pytest

from src import subscribers


def test_add_creates_file(tmp_path):
    path = tmp_path / "subs.json"
    subscribers.add(path, "alice@example.com")
    data = json.loads(path.read_text())
    assert len(data["subscribers"]) == 1
    assert data["subscribers"][0]["email"] == "alice@example.com"
    assert "added_at" in data["subscribers"][0]


def test_email_normalized_lowercase(tmp_path):
    path = tmp_path / "subs.json"
    subscribers.add(path, "  Alice@Example.COM ")
    assert subscribers.list_emails(path) == ["alice@example.com"]


def test_duplicate_add_raises(tmp_path):
    path = tmp_path / "subs.json"
    subscribers.add(path, "a@b.com")
    with pytest.raises(subscribers.SubscriberError, match="already subscribed"):
        subscribers.add(path, "a@b.com")


def test_remove(tmp_path):
    path = tmp_path / "subs.json"
    subscribers.add(path, "a@b.com")
    subscribers.add(path, "c@d.com")
    subscribers.remove(path, "a@b.com")
    assert subscribers.list_emails(path) == ["c@d.com"]


def test_remove_unknown_raises(tmp_path):
    path = tmp_path / "subs.json"
    with pytest.raises(subscribers.SubscriberError, match="not subscribed"):
        subscribers.remove(path, "nobody@nowhere.com")


@pytest.mark.parametrize("bad", ["", "no-at-sign", "a@b", "a @b.com", "@b.com"])
def test_invalid_email_rejected(tmp_path, bad):
    path = tmp_path / "subs.json"
    with pytest.raises(subscribers.SubscriberError):
        subscribers.add(path, bad)


def test_list_empty(tmp_path):
    path = tmp_path / "subs.json"
    assert subscribers.list_emails(path) == []
