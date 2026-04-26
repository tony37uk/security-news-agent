"""Subscriber list management — backed by a JSON file."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

# Pragmatic email validation. RFC-perfect validation isn't worth the cost here.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SubscriberError(ValueError):
    """Raised on bad input or duplicate operations."""


def _normalize(email: str) -> str:
    return email.strip().lower()


def _validate(email: str) -> str:
    email = _normalize(email)
    if not _EMAIL_RE.match(email):
        raise SubscriberError(f"Not a valid email address: {email!r}")
    return email


def load(path: Path) -> dict:
    """Load the subscribers file, creating an empty one if missing."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        save(path, {"subscribers": []})
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("subscribers", [])
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def list_emails(path: Path) -> list[str]:
    """Return only the email addresses, in stable insertion order."""
    data = load(path)
    return [s["email"] for s in data["subscribers"]]


def add(path: Path, email: str) -> str:
    email = _validate(email)
    data = load(path)
    if any(s["email"] == email for s in data["subscribers"]):
        raise SubscriberError(f"{email} is already subscribed")
    data["subscribers"].append({
        "email": email,
        "added_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    save(path, data)
    return email


def remove(path: Path, email: str) -> str:
    email = _validate(email)
    data = load(path)
    before = len(data["subscribers"])
    data["subscribers"] = [s for s in data["subscribers"] if s["email"] != email]
    if len(data["subscribers"]) == before:
        raise SubscriberError(f"{email} is not subscribed")
    save(path, data)
    return email
