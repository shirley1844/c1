"""
Player state management — tracks individual player state across modes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlayerBase:
    """Base player state, shared across all modes."""
    player_id: str
    name: str = ""
    score: float = 0.0
    reputation: float = 50.0          # 0-100, affects interactions
    alive: bool = True
    decisions_made: int = 0
    decisions_missed: int = 0

    def to_dict(self) -> dict:
        return {
            "player_id": self.player_id,
            "name": self.name,
            "score": self.score,
            "reputation": self.reputation,
            "alive": self.alive,
            "decisions_made": self.decisions_made,
            "decisions_missed": self.decisions_missed,
        }


@dataclass
class TraderPlayer(PlayerBase):
    """Player state for Star Trade Wars mode."""
    credits: float = 10000.0           # Starting money
    inventory: dict[str, int] = field(default_factory=dict)    # commodity -> quantity
    warehouse_capacity: int = 100
    trade_history: list[dict] = field(default_factory=list)
    insider_info: list[dict] = field(default_factory=list)     # Secret events/tips
    contribution_to_station: float = 0.0  # How much player contributed to collective

    @property
    def inventory_used(self) -> int:
        return sum(self.inventory.values())

    @property
    def inventory_free(self) -> int:
        return self.warehouse_capacity - self.inventory_used

    @property
    def net_worth(self) -> float:
        """Net worth is credits + estimated inventory value."""
        # Actual value depends on current market prices (calculated externally)
        return self.credits

    def can_buy(self, quantity: int, price: float) -> bool:
        total_cost = quantity * price
        return (
            self.credits >= total_cost
            and self.inventory_free >= quantity
        )

    def to_dict(self) -> dict:
        base = super().to_dict()
        base.update({
            "credits": self.credits,
            "inventory": self.inventory.copy(),
            "warehouse_capacity": self.warehouse_capacity,
            "inventory_used": self.inventory_used,
            "contribution_to_station": self.contribution_to_station,
        })
        return base


@dataclass
class FactionLeader(PlayerBase):
    """Player state for Exodus Ship mode."""
    faction: str = ""
    population: int = 100
    resources: dict[str, float] = field(default_factory=dict)
    special_ability: str = ""
    hidden_agenda: str = ""
    hidden_agenda_progress: float = 0.0
    influence: float = 50.0            # Voting weight modifier
    morale: float = 70.0               # Faction morale (affects efficiency)

    @property
    def vote_weight(self) -> float:
        """Vote weight based on population and influence."""
        return (self.population / 100.0) * (self.influence / 50.0)

    def to_dict(self) -> dict:
        base = super().to_dict()
        base.update({
            "faction": self.faction,
            "population": self.population,
            "resources": self.resources.copy(),
            "special_ability": self.special_ability,
            "influence": self.influence,
            "morale": self.morale,
            "vote_weight": round(self.vote_weight, 2),
        })
        # Note: hidden_agenda is NOT included in public dict
        return base

    def to_private_dict(self) -> dict:
        """Full state including secrets — only shown to the player themselves."""
        d = self.to_dict()
        d.update({
            "hidden_agenda": self.hidden_agenda,
            "hidden_agenda_progress": self.hidden_agenda_progress,
        })
        return d


@dataclass
class Commander(PlayerBase):
    """Player state for Galactic Command mode."""
    fleet_total: int = 10              # Total ships
    fleet_deployed: dict[str, int] = field(default_factory=dict)  # sector -> ships
    fleet_reserve: int = 10            # Ships in reserve
    tech_level: dict[str, int] = field(default_factory=dict)     # tech_type -> level
    resources: dict[str, float] = field(default_factory=dict)
    territories: list[str] = field(default_factory=list)
    defense_contribution: float = 0.0  # Contribution to collective defense
    base_sector: str = ""

    @property
    def deployed_ships(self) -> int:
        return sum(self.fleet_deployed.values())

    @property
    def available_ships(self) -> int:
        return self.fleet_total - self.deployed_ships

    def can_deploy(self, count: int) -> bool:
        return self.available_ships >= count

    def to_dict(self) -> dict:
        base = super().to_dict()
        base.update({
            "fleet_total": self.fleet_total,
            "fleet_deployed": self.fleet_deployed.copy(),
            "available_ships": self.available_ships,
            "tech_level": self.tech_level.copy(),
            "resources": self.resources.copy(),
            "territories": self.territories.copy(),
            "defense_contribution": self.defense_contribution,
            "base_sector": self.base_sector,
        })
        return base
