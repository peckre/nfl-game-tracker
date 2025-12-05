import asyncio
from typing import Any, Dict, List, Optional

import httpx


class ESPNClient:
    """Lightweight client for ESPN NFL endpoints."""

    def __init__(self, scoreboard_url: str, summary_url_template: str) -> None:
        self.scoreboard_url = scoreboard_url
        self.summary_url_template = summary_url_template
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))

    async def close(self) -> None:
        await self._client.aclose()

    async def fetch_scoreboard(self) -> Dict[str, Any]:
        response = await self._client.get(self.scoreboard_url)
        response.raise_for_status()
        return response.json()

    async def fetch_summary(self, event_id: str) -> Dict[str, Any]:
        url = self.summary_url_template.format(event_id=event_id)
        response = await self._client.get(url)
        response.raise_for_status()
        return response.json()

    async def fetch_summaries_for_events(self, event_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """Fetch summaries concurrently for a list of event IDs."""

        summaries: Dict[str, Dict[str, Any]] = {}

        async def _fetch(event_id: str) -> None:
            try:
                summaries[event_id] = await self.fetch_summary(event_id)
            except httpx.HTTPError:
                # Ignore individual failures; caller can decide how to handle missing data.
                summaries[event_id] = {}

        await asyncio.gather(*[_fetch(event_id) for event_id in event_ids])
        return summaries

    async def __aenter__(self) -> "ESPNClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> Optional[bool]:
        await self.close()
        return None
