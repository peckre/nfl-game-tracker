import asyncio
from typing import List

import discord
from discord.ext import commands

from .monitor import GameMonitor


class TrackerBot(commands.Bot):
    def __init__(self, monitor: GameMonitor, thresholds: List[float]) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self.monitor = monitor
        self.monitor.set_thresholds(thresholds)
        self._register_commands()

    def _register_commands(self) -> None:
        @self.command(name="thresholds")
        async def thresholds(ctx: commands.Context, *values: str):
            if not values:
                await ctx.send(f"Current thresholds: {', '.join(str(t) for t in self.monitor.thresholds)}")
                return
            new_values: List[float] = []
            for value in values:
                try:
                    new_values.append(float(value))
                except ValueError:
                    await ctx.send(f"Invalid number: {value}")
                    return
            self.monitor.set_thresholds(new_values)
            await ctx.send(
                f"Updated thresholds to: {', '.join(str(t) for t in self.monitor.thresholds)} (notifications reset)"
            )

        @self.command(name="status")
        async def status(ctx: commands.Context, *, team: str = ""):
            if not team:
                snapshots = self.monitor.get_snapshots()
                if not snapshots:
                    await ctx.send("No active games tracked right now.")
                    return
                await ctx.send("\n\n".join(self._format_snapshot(s) for s in snapshots))
                return

            snapshot = self.monitor.get_snapshot_for_team(team)
            if not snapshot:
                await ctx.send("No matching game found for that team.")
                return
            await ctx.send(self._format_snapshot(snapshot))

    def _format_snapshot(self, snapshot) -> str:
        win_prob_text = ", ".join(
            f"{team}: {prob*100:.1f}%" for team, prob in snapshot.win_probabilities.items()
        )
        return (
            f"{snapshot.away_team} {snapshot.away_score} @ {snapshot.home_team} {snapshot.home_score}\n"
            f"Records: {snapshot.away_team} {snapshot.away_record}, {snapshot.home_team} {snapshot.home_record}\n"
            f"Clock: {snapshot.game_clock} | Period: {snapshot.period} | Status: {snapshot.status}\n"
            f"Situation: {snapshot.down_distance} | Possession: {snapshot.possession} | Yard line: {snapshot.yard_line}\n"
            f"Win probabilities: {win_prob_text or 'N/A'}"
        )

    async def close(self) -> None:
        await super().close()
