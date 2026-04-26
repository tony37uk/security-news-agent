# Security News Agent — Docker image
# Includes cron for built-in daily scheduling so the container is fully
# self-contained on Windows / Docker Desktop.

FROM python:3.12-slim

# Install cron + tzdata (needed for ZoneInfo on slim images)
RUN apt-get update \
    && apt-get install -y --no-install-recommends cron tzdata \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/London

WORKDIR /app

# Install Python dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code.
COPY src/ ./src/
COPY docker/entrypoint.sh /entrypoint.sh
COPY docker/crontab /etc/cron.d/security-agent

# Cron requires the file to be owned by root and have specific perms.
RUN chmod 0644 /etc/cron.d/security-agent \
    && chmod +x /entrypoint.sh \
    && touch /var/log/cron.log

# Mount points for config and subscribers (override via -v at runtime).
VOLUME ["/app/config"]

ENTRYPOINT ["/entrypoint.sh"]
CMD ["cron"]
