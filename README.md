# NFL Game Tracker

An asynchronous Python service that tracks NFL games from ESPN and posts Discord notifications when win probability thresholds are crossed. It also exposes a Discord bot for on-demand status updates and adjusting notification thresholds without restarting the service.

## Features
- Polls the ESPN NFL scoreboard and per-game summary endpoints for scores, game state, and win probabilities.
- Sends Discord webhook alerts when a team's win probability crosses configured thresholds (default 80% and 90%) and when it falls back below those thresholds.
- Tracks multiple simultaneous games and continues monitoring throughout each contest.
- Discord bot commands:
  - `!thresholds` to view current thresholds.
  - `!thresholds 0.75 0.9 0.98` to update thresholds and reset notification state.
  - `!status` to list snapshots for all active games.
  - `!status <team>` to retrieve the current snapshot for a specific team.
- Configurable poll interval and webhook/bot credentials via environment variables.
- Systemd service unit for running on Ubuntu with automatic restart.

## Configuration
Set environment variables before starting the service or populate them in the systemd unit file:

- `DISCORD_WEBHOOK_URL` – Discord webhook URL for threshold notifications.
- `DISCORD_BOT_TOKEN` – Discord bot token (leave empty to disable the bot and run only webhook notifications).
- `THRESHOLDS` – Comma-separated list of win probability thresholds (e.g., `0.8,0.9`).
- `POLL_INTERVAL_SECONDS` – Seconds between ESPN polls (default: 30).
- `LOG_LEVEL` – Logging verbosity (`DEBUG`, `INFO`, `WARNING`, etc.); defaults to `INFO`.

## Installation
1. Install Python 3.10+ and create the working directory:
   ```bash
   sudo mkdir -p /opt/nfl-game-tracker
   sudo chown "$USER" /opt/nfl-game-tracker
   ```
2. Copy the repository files into `/opt/nfl-game-tracker`.
3. Install dependencies:
   ```bash
   cd /opt/nfl-game-tracker
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Set your environment variables in `systemd/nfl-tracker.service` or your shell.

## Running manually
```bash
source /opt/nfl-game-tracker/.venv/bin/activate
python -m nfl_tracker
```
Logs (printed to stdout/stderr or captured by systemd) include ESPN request statuses, threshold notifications, and errors for webhook or API failures. Increase verbosity with `LOG_LEVEL=DEBUG` to view per-request details.

## Systemd service (Ubuntu)
1. Copy the provided unit file:
   ```bash
   sudo cp systemd/nfl-tracker.service /etc/systemd/system/nfl-tracker.service
   ```
2. Edit `/etc/systemd/system/nfl-tracker.service` to set `DISCORD_WEBHOOK_URL`, `DISCORD_BOT_TOKEN`, `THRESHOLDS`, and `POLL_INTERVAL_SECONDS`.
3. Reload systemd and start the service:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable nfl-tracker --now
   sudo systemctl status nfl-tracker
   ```

## Notes and recommended improvements
- Add persistent logging (e.g., to journald or a file) for visibility into ESPN request failures and Discord webhook responses.
- Consider caching ESPN responses to reduce API calls during heavy game slates.
- If you want higher reliability, wrap outbound calls with retries and backoff and add structured error monitoring (e.g., Sentry).
- The bot currently responds to text commands; adding slash commands is straightforward with the existing Discord intents configuration.
