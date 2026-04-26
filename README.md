# Security News Agent

A self-contained agent that collects IT security stories from the last 24 hours and emails a digest to a configurable subscriber list. Runs on Windows via Docker, with a CLI for managing subscribers and switching between SMTP, Gmail, Office 365, SendGrid, or Mailgun for delivery.

## What it does

1. Pulls stories from a list of well-known security RSS/Atom feeds (Krebs, BleepingComputer, The Hacker News, Dark Reading, SecurityWeek, CISA, Schneier, Threatpost — fully editable).
2. Filters to entries published within a configurable lookback window (default 24 hours), deduplicates by URL, and sorts newest first.
3. Renders an HTML + plain-text digest and sends it to every subscriber.
4. On schedule, via cron inside the container — no Windows Task Scheduler setup required.

## Quick start (Windows + Docker Desktop)

```powershell
# 1. Clone your fork
git clone https://github.com/YOUR_USERNAME/security-news-agent.git
cd security-news-agent

# 2. Create your config from the templates
copy config\config.example.yaml config\config.yaml
copy config\subscribers.example.json config\subscribers.json
copy .env.example .env

# 3. Edit config\config.yaml — pick an email provider and fill in details
# 4. Edit .env — add the password / API key for your provider

# 5. Build the image
docker compose build

# 6. Add a subscriber
docker compose run --rm agent subscribe add you@example.com

# 7. Preview without sending
docker compose run --rm agent run --dry-run

# 8. Start the scheduled service (runs daily at 08:00 in container TZ)
docker compose up -d

# 9. Check it's running
docker compose logs -f agent
```

## Managing subscribers

```powershell
docker compose run --rm agent subscribe add alice@example.com
docker compose run --rm agent subscribe remove alice@example.com
docker compose run --rm agent subscribe list
```

The list lives in `config/subscribers.json`. Because `config/` is bind-mounted, edits persist across container restarts and you can also commit (or deliberately not commit — see `.gitignore`) the file directly.

## Email provider configuration

`config.yaml` has a block for each supported provider. Set `email.provider` to one of `smtp_generic`, `gmail`, `office365`, `sendgrid`, `mailgun`, then fill in the matching block.

Secrets should go in environment variables, never in the YAML:

| Provider     | Env var                              |
| ------------ | ------------------------------------ |
| SMTP / Gmail / O365 | `SECURITY_AGENT_SMTP_PASSWORD`       |
| SendGrid     | `SECURITY_AGENT_SENDGRID_API_KEY`    |
| Mailgun      | `SECURITY_AGENT_MAILGUN_API_KEY`     |

For Gmail, generate an [App Password](https://support.google.com/accounts/answer/185833) — your normal Google password won't work.

## Changing the schedule

Edit `docker/crontab` and rebuild the image. The default `0 8 * * *` runs once a day at 08:00 in the container's `TZ` (set via `.env`).

## Running outside Docker

The agent is plain Python and runs natively if you prefer:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m src.agent run --dry-run
```

You can then trigger it from Windows Task Scheduler if you don't want Docker.

## Project layout

```
src/
  agent.py         # CLI entry point
  feeds.py         # RSS fetching, parsing, dedup
  digest.py        # HTML + text rendering
  emailer.py       # SMTP / SendGrid / Mailgun dispatch
  subscribers.py   # JSON-backed subscriber list
config/
  config.example.yaml
  subscribers.example.json
docker/
  crontab
  entrypoint.sh
tests/
  test_feeds.py
  test_digest.py
  test_subscribers.py
```

## Development

```bash
pip install -r requirements-dev.txt
pytest -v
```

CI runs on every push (see `.github/workflows/ci.yml`) — tests on Python 3.11 and 3.12, plus a Docker build sanity check.

## Adding or removing feeds

Edit `feeds:` in `config.yaml`. Any RSS or Atom URL works. If a feed is consistently empty in your digest, check that its entries include `<pubDate>` or `<updated>` — items without a usable date are skipped.

## Security notes

- `.env`, `config/config.yaml`, and `config/subscribers.json` are git-ignored by default. Only the `*.example.*` files are committed.
- The agent sends one message per recipient so addresses are never exposed to each other in `To:` headers.
- No outbound calls are made other than to the configured RSS feeds and your chosen email provider.

## License

MIT — see `LICENSE`.
