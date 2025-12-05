import os
from typing import List


class Config:
    """Application configuration pulled from environment variables."""

    def __init__(self) -> None:
        self.discord_webhook_url = os.getenv(
            "DISCORD_WEBHOOK_URL",
            "https://discordapp.com/api/webhooks/1446552553130164377/ngX_1FNVUtNG6FCWylvm3PY7zsi1siDT42qTIn2jcvyEJhgPMRGuC8RQ_zA0-9g_UVNd",
        )
        self.discord_bot_token = os.getenv("DISCORD_BOT_TOKEN", "")
        self.poll_interval_seconds = int(os.getenv("POLL_INTERVAL_SECONDS", "30"))
        self.thresholds = self._parse_thresholds(os.getenv("THRESHOLDS", "0.8,0.9"))
        self.log_level = os.getenv("LOG_LEVEL", "INFO").upper()
        self.espn_scoreboard_url = (
            "https://site.api.espn.com/apis/v2/sports/football/nfl/scoreboard"
        )
        self.espn_summary_url_template = (
            "https://site.web.api.espn.com/apis/v2/sports/football/nfl/summary?event={event_id}"
        )

    @staticmethod
    def _parse_thresholds(raw: str) -> List[float]:
        thresholds: List[float] = []
        for piece in raw.split(","):
            piece = piece.strip()
            if not piece:
                continue
            try:
                thresholds.append(float(piece))
            except ValueError:
                continue
        # Keep them sorted and unique
        thresholds = sorted(set(thresholds))
        return thresholds or [0.8, 0.9]
