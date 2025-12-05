import asyncio
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

from .espn_client import ESPNClient
from .notifier import DiscordNotifier


@dataclass
class GameSnapshot:
    event_id: str
    home_team: str
    away_team: str
    home_score: str
    away_score: str
    home_record: str
    away_record: str
    game_clock: str
    period: str
    down_distance: str
    yard_line: str
    possession: str
    win_probabilities: Dict[str, float]
    status: str


class GameMonitor:
    def __init__(
        self,
        client: ESPNClient,
        notifier: DiscordNotifier,
        thresholds: List[float],
        poll_interval_seconds: int = 30,
    ) -> None:
        self.client = client
        self.notifier = notifier
        self.thresholds: List[float] = sorted(thresholds)
        self.poll_interval_seconds = poll_interval_seconds
        self._threshold_state: Dict[str, Dict[str, Dict[float, bool]]] = {}
        self._snapshots: Dict[str, GameSnapshot] = {}
        self._lock = asyncio.Lock()
        self._logger = logging.getLogger(self.__class__.__name__)

    def set_thresholds(self, thresholds: List[float]) -> None:
        self.thresholds = sorted(thresholds)
        # Reset state so fresh notifications are emitted for new levels.
        self._threshold_state = {}
        self._logger.info("Thresholds updated to %s; notification state reset", self.thresholds)

    def get_snapshots(self) -> List[GameSnapshot]:
        return list(self._snapshots.values())

    def get_snapshot_for_team(self, team_query: str) -> Optional[GameSnapshot]:
        team_query_lower = team_query.lower()
        for snapshot in self._snapshots.values():
            if team_query_lower in snapshot.home_team.lower() or team_query_lower in snapshot.away_team.lower():
                return snapshot
        return None

    async def run(self) -> None:
        self._logger.info(
            "Starting monitor loop: poll_interval=%ss, thresholds=%s",
            self.poll_interval_seconds,
            self.thresholds,
        )
        while True:
            try:
                await self.poll_once()
            except Exception:
                # Keep the monitor alive but surface details for diagnosis.
                self._logger.exception("Unexpected error during poll loop")
            await asyncio.sleep(self.poll_interval_seconds)

    async def poll_once(self) -> None:
        self._logger.debug("Polling ESPN scoreboard")
        scoreboard = await self.client.fetch_scoreboard()
        events = scoreboard.get("events", [])
        self._logger.info("Fetched %d events from scoreboard", len(events))
        event_ids = [event.get("id", "") for event in events if event.get("id")]
        summaries = await self.client.fetch_summaries_for_events(event_ids)

        async with self._lock:
            for event in events:
                event_id = event.get("id")
                if not event_id:
                    self._logger.warning("Encountered event without ID; skipping: %s", event)
                    continue
                summary = summaries.get(event_id, {})
                snapshot = self._build_snapshot(event, summary)
                if not snapshot:
                    self._logger.debug("Skipping incomplete snapshot for event_id=%s", event_id)
                    continue
                self._snapshots[event_id] = snapshot
                await self._process_thresholds(snapshot)

    async def _process_thresholds(self, snapshot: GameSnapshot) -> None:
        event_state = self._threshold_state.setdefault(snapshot.event_id, {})
        for team_name, probability in snapshot.win_probabilities.items():
            team_state = event_state.setdefault(team_name, {})
            for threshold in self.thresholds:
                above = probability >= threshold
                previous = team_state.get(threshold, False)
                if above and not previous:
                    await self._notify(snapshot, team_name, probability, threshold, crossed=True)
                elif not above and previous:
                    await self._notify(snapshot, team_name, probability, threshold, crossed=False)
                team_state[threshold] = above

    async def _notify(
        self,
        snapshot: GameSnapshot,
        team_name: str,
        probability: float,
        threshold: float,
        crossed: bool,
    ) -> None:
        direction = "above" if crossed else "below"
        message = (
            f"{team_name} win probability is {probability*100:.1f}% ({direction} {threshold*100:.0f}%).\n"
            f"Score: {snapshot.away_team} {snapshot.away_score} @ {snapshot.home_team} {snapshot.home_score}.\n"
            f"Records: {snapshot.away_team} {snapshot.away_record}, {snapshot.home_team} {snapshot.home_record}.\n"
            f"Clock: {snapshot.game_clock} | Period: {snapshot.period}.\n"
            f"Situation: {snapshot.down_distance} | Possession: {snapshot.possession} | Yard line: {snapshot.yard_line}."
        )
        self._logger.info(
            "Notification: %s %s %.1f%% for threshold %.0f%%",
            team_name,
            "crossed above" if crossed else "dropped below",
            probability * 100,
            threshold * 100,
        )
        await self.notifier.send_message(message)

    def _build_snapshot(self, event: Dict, summary: Dict) -> Optional[GameSnapshot]:
        competitions = event.get("competitions", [])
        if not competitions:
            return None
        competition = competitions[0]
        competitors = competition.get("competitors", [])
        if len(competitors) != 2:
            return None

        home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
        away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[-1])

        def get_record(team: Dict) -> str:
            records = team.get("records") or team.get("record") or []
            if records:
                return records[0].get("summary", "?")
            return "?"

        home_team = home.get("team", {}).get("displayName") or home.get("team", {}).get("shortDisplayName", "Home")
        away_team = away.get("team", {}).get("displayName") or away.get("team", {}).get("shortDisplayName", "Away")
        home_score = home.get("score", "0")
        away_score = away.get("score", "0")
        home_record = get_record(home)
        away_record = get_record(away)

        situation = competition.get("situation", {})
        down_distance = situation.get("downDistanceText") or situation.get("shortDownDistanceText") or "N/A"
        yard_line = situation.get("yardLineText") or str(situation.get("yardLine", "N/A"))
        possession_id = situation.get("possession")
        possession = self._team_name_from_id(competitors, possession_id) if possession_id else "N/A"
        game_clock = competition.get("status", {}).get("displayClock", "0:00")
        period = competition.get("status", {}).get("period", "?")

        win_probs = self._win_probabilities(summary, competition, home, away)
        status_text = competition.get("status", {}).get("type", {}).get("detail", "")

        return GameSnapshot(
            event_id=event.get("id", ""),
            home_team=home_team,
            away_team=away_team,
            home_score=home_score,
            away_score=away_score,
            home_record=home_record,
            away_record=away_record,
            game_clock=game_clock,
            period=str(period),
            down_distance=down_distance,
            yard_line=yard_line,
            possession=possession,
            win_probabilities=win_probs,
            status=status_text,
        )

    def _team_name_from_id(self, competitors: List[Dict], team_id: Optional[str]) -> str:
        if not team_id:
            return "N/A"
        for competitor in competitors:
            if competitor.get("id") == team_id or competitor.get("team", {}).get("id") == team_id:
                return competitor.get("team", {}).get("displayName") or competitor.get("team", {}).get("shortDisplayName", "")
        return "N/A"

    def _win_probabilities(
        self,
        summary: Dict,
        competition: Dict,
        home: Dict,
        away: Dict,
    ) -> Dict[str, float]:
        probabilities: Dict[str, float] = {}
        latest = None
        winprobability = summary.get("winprobability")
        if isinstance(winprobability, list) and winprobability:
            latest = winprobability[-1]
        elif isinstance(winprobability, dict):
            latest = winprobability

        if latest:
            home_prob = latest.get("homeWinPercentage")
            away_prob = latest.get("awayWinPercentage")
            if home_prob is not None:
                probabilities[home.get("team", {}).get("displayName", "Home")] = float(home_prob)
            if away_prob is not None:
                probabilities[away.get("team", {}).get("displayName", "Away")] = float(away_prob)

        # Fallback if predictor is available on the competition payload.
        predictor = competition.get("predictor", {})
        if not probabilities and predictor:
            prob = predictor.get("homeTeam", {}).get("gameProjection")
            if prob is not None:
                probabilities[home.get("team", {}).get("displayName", "Home")] = float(prob)
            prob = predictor.get("awayTeam", {}).get("gameProjection")
            if prob is not None:
                probabilities[away.get("team", {}).get("displayName", "Away")] = float(prob)

        return probabilities
