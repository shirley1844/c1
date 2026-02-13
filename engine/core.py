"""
Core game engine — manages game lifecycle, rounds, and state.
"""

from __future__ import annotations

import uuid
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Any


class GameStatus(Enum):
    WAITING = "waiting"        # Waiting for players to join
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    FINISHED = "finished"
    FAILED = "failed"          # Collective failure (everyone loses)


class RoundPhase(Enum):
    EVENT = "event"            # New event announced
    DECISION = "decision"      # Players making decisions
    RESOLUTION = "resolution"  # Resolving outcomes
    SETTLEMENT = "settlement"  # Calculating results


@dataclass
class GameConfig:
    """Configuration for a game session."""
    mode: str                          # "star_trade" | "exodus_ship" | "galactic_command"
    max_rounds: int = 14               # Default: 14 rounds (~7 days with 2 rounds/day)
    max_players: int = 8
    min_players: int = 3
    decision_window_seconds: int = 43200  # 12 hours per decision window
    allow_late_join: bool = False
    event_source: str = "preset"       # "preset" | "ai" | "manual"
    difficulty: str = "normal"         # "easy" | "normal" | "hard" | "brutal"


@dataclass
class GameState:
    """The full state of a game session."""
    game_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    config: GameConfig = field(default_factory=lambda: GameConfig(mode="star_trade"))
    status: GameStatus = GameStatus.WAITING
    current_round: int = 0
    current_phase: RoundPhase = RoundPhase.EVENT
    players: dict[str, Any] = field(default_factory=dict)
    events_history: list[dict] = field(default_factory=list)
    current_event: dict | None = None
    global_state: dict = field(default_factory=dict)    # Mode-specific global state
    round_decisions: dict[str, Any] = field(default_factory=dict)  # player_id -> decision
    round_results: list[dict] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    collective_health: float = 100.0   # 0-100, represents collective survival

    @property
    def is_active(self) -> bool:
        return self.status == GameStatus.IN_PROGRESS

    @property
    def is_collective_failure(self) -> bool:
        return self.collective_health <= 0


class GameEngine:
    """
    Abstract base game engine. Each mode extends this with specific mechanics.
    
    Game loop:
        1. Start game
        2. For each round:
           a. Generate/select event
           b. Apply event effects to game state
           c. Collect player decisions
           d. Resolve decisions + event outcomes
           e. Update scores and collective health
           f. Check win/loss conditions
        3. End game, compute final scores
    """

    def __init__(self, config: GameConfig):
        self.state = GameState(config=config)
        self._event_handlers: list = []
        self._decision_validators: list = []

    @property
    def game_id(self) -> str:
        return self.state.game_id

    # ── Player Management ──────────────────────────────────────────

    def add_player(self, player_id: str, player_data: dict | None = None) -> bool:
        """Add a player to the game. Returns True if successful."""
        if self.state.status != GameStatus.WAITING:
            if not self.state.config.allow_late_join:
                return False
        if len(self.state.players) >= self.state.config.max_players:
            return False
        if player_id in self.state.players:
            return False

        self.state.players[player_id] = self._create_player_state(
            player_id, player_data or {}
        )
        return True

    def remove_player(self, player_id: str) -> bool:
        """Remove a player from the game."""
        if player_id in self.state.players:
            del self.state.players[player_id]
            return True
        return False

    # ── Game Lifecycle ─────────────────────────────────────────────

    def start_game(self) -> bool:
        """Start the game if enough players have joined."""
        if self.state.status != GameStatus.WAITING:
            return False
        if len(self.state.players) < self.state.config.min_players:
            return False

        self.state.status = GameStatus.IN_PROGRESS
        self.state.current_round = 0
        self._initialize_global_state()
        return True

    def advance_round(self, event: dict | None = None) -> dict:
        """
        Advance to the next round. This is the main game loop step.
        
        Args:
            event: Optional event to use. If None, engine generates one.
            
        Returns:
            Round summary dict.
        """
        if not self.state.is_active:
            return {"error": "Game is not active"}

        self.state.current_round += 1

        # Check if game should end
        if self.state.current_round > self.state.config.max_rounds:
            return self.end_game()

        # Phase 1: Event
        self.state.current_phase = RoundPhase.EVENT
        if event is None:
            event = self._generate_event()
        self.state.current_event = event
        self.state.events_history.append(event)

        # Apply event effects to global state
        self._apply_event_effects(event)

        return {
            "round": self.state.current_round,
            "event": event,
            "phase": "awaiting_decisions",
            "game_state_summary": self._get_public_state_summary(),
        }

    def submit_decision(self, player_id: str, decision: dict) -> dict:
        """
        Submit a player's decision for the current round.
        
        Returns:
            Validation result.
        """
        if not self.state.is_active:
            return {"success": False, "error": "Game is not active"}
        if player_id not in self.state.players:
            return {"success": False, "error": "Player not in game"}

        # Validate decision
        validation = self._validate_decision(player_id, decision)
        if not validation["valid"]:
            return {"success": False, "error": validation["error"]}

        self.state.round_decisions[player_id] = decision
        return {"success": True, "message": "Decision recorded"}

    def resolve_round(self) -> dict:
        """
        Resolve the current round after all decisions are in.
        
        Returns:
            Round resolution summary.
        """
        if not self.state.is_active:
            return {"error": "Game is not active"}

        self.state.current_phase = RoundPhase.RESOLUTION

        # Resolve all decisions
        resolution = self._resolve_decisions()

        # Update collective health
        self._update_collective_health(resolution)

        # Check for collective failure
        if self.state.is_collective_failure:
            self.state.status = GameStatus.FAILED
            return {
                "round": self.state.current_round,
                "resolution": resolution,
                "collective_health": self.state.collective_health,
                "game_over": True,
                "result": "COLLECTIVE FAILURE — Everyone loses!",
            }

        # Settlement phase
        self.state.current_phase = RoundPhase.SETTLEMENT
        settlement = self._settle_round(resolution)

        # Clear round decisions
        self.state.round_decisions = {}
        self.state.round_results.append(settlement)

        return settlement

    def end_game(self) -> dict:
        """End the game and compute final scores."""
        self.state.status = GameStatus.FINISHED
        final_scores = self._compute_final_scores()
        return {
            "game_over": True,
            "result": "GAME COMPLETE",
            "rounds_played": self.state.current_round,
            "collective_health": self.state.collective_health,
            "final_scores": final_scores,
            "winner": max(final_scores, key=final_scores.get) if final_scores else None,
        }

    # ── Introspection ──────────────────────────────────────────────

    def get_player_view(self, player_id: str) -> dict:
        """Get the game state from a specific player's perspective (limited info)."""
        if player_id not in self.state.players:
            return {"error": "Player not in game"}

        return {
            "game_id": self.state.game_id,
            "round": self.state.current_round,
            "max_rounds": self.state.config.max_rounds,
            "phase": self.state.current_phase.value,
            "current_event": self.state.current_event,
            "your_state": self.state.players[player_id],
            "public_info": self._get_public_state_summary(),
            "collective_health": self.state.collective_health,
            "decisions_submitted": list(self.state.round_decisions.keys()),
        }

    def get_full_state(self) -> dict:
        """Get the complete game state (for admin/debugging)."""
        return {
            "game_id": self.state.game_id,
            "status": self.state.status.value,
            "round": self.state.current_round,
            "phase": self.state.current_phase.value,
            "players": self.state.players,
            "current_event": self.state.current_event,
            "global_state": self.state.global_state,
            "collective_health": self.state.collective_health,
            "events_history": self.state.events_history,
        }

    # ── Abstract Methods (to be implemented by each mode) ──────────

    def _create_player_state(self, player_id: str, player_data: dict) -> dict:
        """Create initial state for a new player. Override per mode."""
        return {"id": player_id, "score": 0, **player_data}

    def _initialize_global_state(self) -> None:
        """Initialize mode-specific global state. Override per mode."""
        pass

    def _generate_event(self) -> dict:
        """Generate the next event. Override per mode."""
        return {
            "id": f"event_{self.state.current_round}",
            "title": "Default Event",
            "description": "Nothing happened.",
            "effects": {},
        }

    def _apply_event_effects(self, event: dict) -> None:
        """Apply event effects to global state. Override per mode."""
        pass

    def _validate_decision(self, player_id: str, decision: dict) -> dict:
        """Validate a player's decision. Override per mode."""
        return {"valid": True}

    def _resolve_decisions(self) -> dict:
        """Resolve all player decisions for the round. Override per mode."""
        return {"resolved": True}

    def _update_collective_health(self, resolution: dict) -> None:
        """Update collective health based on resolution. Override per mode."""
        pass

    def _settle_round(self, resolution: dict) -> dict:
        """Settle the round: update scores, prices, etc. Override per mode."""
        return {
            "round": self.state.current_round,
            "resolution": resolution,
            "collective_health": self.state.collective_health,
        }

    def _compute_final_scores(self) -> dict[str, float]:
        """Compute final scores for all players. Override per mode."""
        return {
            pid: pdata.get("score", 0)
            for pid, pdata in self.state.players.items()
        }

    def _get_public_state_summary(self) -> dict:
        """Get publicly visible state summary. Override per mode."""
        return {
            "round": self.state.current_round,
            "player_count": len(self.state.players),
            "collective_health": self.state.collective_health,
        }
