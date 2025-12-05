import logging

import httpx


class DiscordNotifier:
    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))
        self._logger = logging.getLogger(self.__class__.__name__)

    async def close(self) -> None:
        await self._client.aclose()

    async def send_message(self, content: str) -> None:
        if not self.webhook_url:
            self._logger.debug("Webhook URL not provided; skipping send")
            return
        payload = {"content": content}
        try:
            response = await self._client.post(self.webhook_url, json=payload)
            self._logger.debug(
                "Sent Discord webhook with status %s and length %d",
                response.status_code,
                len(response.content or b""),
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            # Swallow errors to keep the monitor alive but emit diagnostics.
            self._logger.error("Failed to send Discord notification: %s", exc, exc_info=True)

    async def __aenter__(self) -> "DiscordNotifier":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()
