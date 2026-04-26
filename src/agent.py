"""Command-line entry point for the security news agent.

Usage examples:
    python -m src.agent run
    python -m src.agent run --dry-run
    python -m src.agent subscribe add alice@example.com
    python -m src.agent subscribe remove alice@example.com
    python -m src.agent subscribe list
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import yaml

from . import digest, emailer, feeds, subscribers

DEFAULT_CONFIG = Path(
    os.environ.get("SECURITY_AGENT_CONFIG", "config/config.yaml")
)
DEFAULT_SUBS = Path(
    os.environ.get("SECURITY_AGENT_SUBSCRIBERS", "config/subscribers.json")
)


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _load_config(path: Path) -> dict:
    if not path.exists():
        sys.exit(
            f"Config file not found: {path}\n"
            f"Copy config/config.example.yaml to {path} and edit it."
        )
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def cmd_run(args: argparse.Namespace) -> int:
    config = _load_config(args.config)
    stories = feeds.fetch_recent_stories(
        feeds=config["feeds"],
        lookback_hours=int(config.get("lookback_hours", 24)),
        max_stories=int(config.get("max_stories", 25)),
    )
    logging.info("Collected %d unique stories", len(stories))

    tz_name = config.get("digest", {}).get("timezone", "UTC")
    prefix = config.get("digest", {}).get("subject_prefix", "[IT Security Digest]")
    lookback = int(config.get("lookback_hours", 24))

    subject = digest.render_subject(stories, prefix, tz_name)
    text_body = digest.render_text(stories, tz_name, lookback)
    html_body = digest.render_html(stories, tz_name, lookback)

    if args.dry_run:
        print("=" * 60)
        print("SUBJECT:", subject)
        print("=" * 60)
        print(text_body)
        return 0

    recipients = subscribers.list_emails(args.subscribers)
    if not recipients:
        logging.warning(
            "No subscribers in %s — nothing to send. "
            "Use 'subscribe add EMAIL' first.",
            args.subscribers,
        )
        return 0

    try:
        emailer.send_digest(
            email_cfg=config["email"],
            recipients=recipients,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
    except emailer.EmailError as exc:
        logging.error("Email send failed: %s", exc)
        return 2
    return 0


def cmd_subscribe(args: argparse.Namespace) -> int:
    try:
        if args.action == "add":
            email = subscribers.add(args.subscribers, args.email)
            print(f"Added: {email}")
        elif args.action == "remove":
            email = subscribers.remove(args.subscribers, args.email)
            print(f"Removed: {email}")
        elif args.action == "list":
            emails = subscribers.list_emails(args.subscribers)
            if not emails:
                print("(no subscribers)")
            else:
                for e in emails:
                    print(e)
    except subscribers.SubscriberError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="security-news-agent")
    parser.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG,
        help=f"Path to config YAML (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument(
        "--subscribers", type=Path, default=DEFAULT_SUBS,
        help=f"Path to subscribers JSON (default: {DEFAULT_SUBS})",
    )
    parser.add_argument("-v", "--verbose", action="store_true")

    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Fetch news and send digest")
    run_p.add_argument(
        "--dry-run", action="store_true",
        help="Print the digest to stdout instead of sending email",
    )
    run_p.set_defaults(func=cmd_run)

    sub_p = sub.add_parser("subscribe", help="Manage subscribers")
    sub_p.add_argument("action", choices=["add", "remove", "list"])
    sub_p.add_argument("email", nargs="?", help="Email address (for add/remove)")
    sub_p.set_defaults(func=cmd_subscribe)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(args.verbose)

    if args.command == "subscribe" and args.action in ("add", "remove") and not args.email:
        parser.error(f"'subscribe {args.action}' requires an email address")

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
