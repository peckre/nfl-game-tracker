import httpx


class DiscordNotifier:
    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))

    async def close(self) -> None:
        await self._client.aclose()

    async def send_message(self, content: str) -> None:
        if not self.webhook_url:
            return
        payload = {"content": content}
        try:
            await self._client.post(self.webhook_url, json=payload)
        except httpx.HTTPError:
            # Swallow errors to keep the monitor alive; logs could be added later.
            pass

    async def __aenter__(self) -> "DiscordNotifier":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()
