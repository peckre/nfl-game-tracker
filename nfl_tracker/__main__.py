import asyncio

from .config import Config
from .discord_bot import TrackerBot
from .espn_client import ESPNClient
from .monitor import GameMonitor
from .notifier import DiscordNotifier


async def run_bot(monitor: GameMonitor, token: str, thresholds):
    bot = TrackerBot(monitor, thresholds)
    try:
        await bot.start(token)
    finally:
        await bot.close()


async def main() -> None:
    config = Config()
    async with ESPNClient(config.espn_scoreboard_url, config.espn_summary_url_template) as client:
        async with DiscordNotifier(config.discord_webhook_url) as notifier:
            monitor = GameMonitor(
                client=client,
                notifier=notifier,
                thresholds=config.thresholds,
                poll_interval_seconds=config.poll_interval_seconds,
            )

            tasks = [asyncio.create_task(monitor.run())]
            if config.discord_bot_token:
                tasks.append(asyncio.create_task(run_bot(monitor, config.discord_bot_token, config.thresholds)))

            await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
