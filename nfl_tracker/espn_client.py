import asyncio
import logging
from typing import Any, Dict, List, Optional

import httpx


class ESPNClient:
    """Lightweight client for ESPN NFL endpoints."""

    def __init__(self, scoreboard_url: str, summary_url_template: str) -> None:
        self.scoreboard_url = scoreboard_url
        self.summary_url_template = summary_url_template
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))
        self._logger = logging.getLogger(self.__class__.__name__)

    async def close(self) -> None:
        await self._client.aclose()

    async def fetch_scoreboard(self) -> Dict[str, Any]:
        try:
            response = await self._client.get(self.scoreboard_url)
            self._logger.debug(
                "Scoreboard request finished with status %s", response.status_code
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            self._logger.error("Failed to fetch scoreboard: %s", exc, exc_info=True)
            raise

    async def fetch_summary(self, event_id: str) -> Dict[str, Any]:
        url = self.summary_url_template.format(event_id=event_id)
        try:
            response = await self._client.get(url)
            self._logger.debug(
                "Summary request for event_id=%s finished with status %s",
                event_id,
                response.status_code,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            self._logger.error(
                "Failed to fetch summary for event_id=%s: %s", event_id, exc, exc_info=True
            )
            raise

    async def fetch_summaries_for_events(self, event_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """Fetch summaries concurrently for a list of event IDs."""

        summaries: Dict[str, Dict[str, Any]] = {}

        async def _fetch(event_id: str) -> None:
            try:
                summaries[event_id] = await self.fetch_summary(event_id)
            except httpx.HTTPError:
                # Ignore individual failures; caller can decide how to handle missing data.
                self._logger.warning(
                    "Summary request failed for event_id=%s; continuing without it",
                    event_id,
                )
                summaries[event_id] = {}

        await asyncio.gather(*[_fetch(event_id) for event_id in event_ids])
        return summaries

    async def __aenter__(self) -> "ESPNClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> Optional[bool]:
        await self.close()
        return None
