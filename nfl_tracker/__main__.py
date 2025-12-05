import asyncio
import logging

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
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)
    logger.info(
        "Starting NFL tracker with thresholds=%s, poll_interval=%ss",
        config.thresholds,
        config.poll_interval_seconds,
    )

    if not config.discord_webhook_url:
        logger.warning("DISCORD_WEBHOOK_URL is not set; notifications will be disabled.")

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
                logger.info("Launching Discord bot for interactive commands.")
                tasks.append(asyncio.create_task(run_bot(monitor, config.discord_bot_token, config.thresholds)))
            else:
                logger.info("DISCORD_BOT_TOKEN not provided; bot will not start.")

            await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
