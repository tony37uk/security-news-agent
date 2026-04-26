#!/bin/sh
# Entrypoint: support three modes
#   cron       (default) — start cron daemon and tail the log
#   run        — run the digest once and exit
#   subscribe  — manage subscribers, e.g. `subscribe add foo@bar.com`
set -e

# Persist current container env vars so cron jobs inherit them.
# Cron strips the environment by default, which breaks SMTP creds passed in
# via `docker run -e`.
printenv | grep -E '^(SECURITY_AGENT_|TZ=)' > /etc/environment || true

case "${1:-cron}" in
  cron)
    echo "Starting cron — digest will run on schedule (see /etc/cron.d/security-agent)"
    cron
    # Tail the log so `docker logs` shows job output and PID 1 stays alive.
    tail -F /var/log/cron.log
    ;;
  run)
    shift
    exec python -m src.agent run "$@"
    ;;
  subscribe)
    shift
    exec python -m src.agent subscribe "$@"
    ;;
  *)
    # Pass through anything else (useful for shell access, etc.)
    exec "$@"
    ;;
esac
