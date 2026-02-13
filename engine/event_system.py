"""
Event system — manages event generation, chains, and AI integration.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class EventTemplate:
    """Template for a game event."""
    id: str
    title: str
    description: str
    category: str                      # military / economic / social / natural / tech
    effects: dict[str, Any] = field(default_factory=dict)
    duration: int = 1                  # Rounds this event lasts
    follow_ups: list[dict] = field(default_factory=list)  # Weighted follow-up events
    collective_challenge: dict | None = None  # Requires collective action
    visibility: str = "public"         # public / partial / secret
    player_actions: list[dict] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    weight: float = 1.0               # Selection weight

    def to_event(self, round_num: int) -> dict:
        """Convert template to an actual event instance."""
        return {
            "id": f"{self.id}_r{round_num}",
            "template_id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "effects": self.effects.copy(),
            "duration": self.duration,
            "collective_challenge": self.collective_challenge,
            "visibility": self.visibility,
            "player_actions": self.player_actions,
            "round": round_num,
        }


class EventChain:
    """
    Represents a chain of causally related events.
    
    Example:
        Border Skirmish → [Full War (40%), Ceasefire (30%), Cold War (30%)]
        Full War → [Pyrrhic Victory (50%), Defeat (50%)]
    """

    def __init__(self, chain_id: str, root_event_id: str):
        self.chain_id = chain_id
        self.root_event_id = root_event_id
        self.current_event_id: str | None = None
        self.transitions: dict[str, list[tuple[str, float]]] = {}  # event_id -> [(next_id, probability)]
        self.history: list[str] = []

    def add_transition(self, from_id: str, to_id: str, probability: float):
        """Add a transition between events in the chain."""
        if from_id not in self.transitions:
            self.transitions[from_id] = []
        self.transitions[from_id].append((to_id, probability))

    def advance(self) -> str | None:
        """Advance to the next event in the chain based on probabilities."""
        current = self.current_event_id or self.root_event_id
        if current not in self.transitions:
            return None  # Chain ended

        options = self.transitions[current]
        if not options:
            return None

        # Weighted random selection
        ids, weights = zip(*options)
        total = sum(weights)
        normalized = [w / total for w in weights]
        next_id = random.choices(ids, weights=normalized, k=1)[0]

        self.history.append(current)
        self.current_event_id = next_id
        return next_id


class EventPool:
    """
    Manages a pool of event templates and handles selection logic.
    """

    def __init__(self):
        self.templates: dict[str, EventTemplate] = {}
        self.chains: dict[str, EventChain] = {}
        self.active_chains: list[EventChain] = []
        self.used_event_ids: set[str] = set()

    def load_from_json(self, path: str | Path) -> int:
        """Load event templates from a JSON file. Returns number loaded."""
        path = Path(path)
        if not path.exists():
            return 0

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        count = 0
        for evt_data in data.get("events", []):
            template = EventTemplate(
                id=evt_data["id"],
                title=evt_data["title"],
                description=evt_data["description"],
                category=evt_data.get("category", "general"),
                effects=evt_data.get("effects", {}),
                duration=evt_data.get("duration", 1),
                follow_ups=evt_data.get("follow_ups", []),
                collective_challenge=evt_data.get("collective_challenge"),
                visibility=evt_data.get("visibility", "public"),
                player_actions=evt_data.get("player_actions", []),
                tags=evt_data.get("tags", []),
                weight=evt_data.get("weight", 1.0),
            )
            self.templates[template.id] = template
            count += 1

        # Load chains
        for chain_data in data.get("chains", []):
            chain = EventChain(
                chain_id=chain_data["id"],
                root_event_id=chain_data["root"],
            )
            for transition in chain_data.get("transitions", []):
                chain.add_transition(
                    transition["from"],
                    transition["to"],
                    transition.get("probability", 0.5),
                )
            self.chains[chain.chain_id] = chain

        return count

    def add_template(self, template: EventTemplate):
        """Add a single event template."""
        self.templates[template.id] = template

    def select_event(
        self,
        round_num: int,
        game_state: dict | None = None,
        category_filter: str | None = None,
        exclude_used: bool = True,
    ) -> dict | None:
        """
        Select an event from the pool.
        
        Priority:
        1. Active event chains (continue existing storylines)
        2. Start a new chain if available
        3. Select a standalone event
        """
        # Try to continue active chains first
        for chain in self.active_chains:
            next_id = chain.advance()
            if next_id and next_id in self.templates:
                template = self.templates[next_id]
                self.used_event_ids.add(next_id)
                return template.to_event(round_num)

        # Clean up finished chains
        self.active_chains = [
            c for c in self.active_chains
            if c.current_event_id in c.transitions
        ]

        # Try to start a new chain
        available_chains = [
            c for cid, c in self.chains.items()
            if c.root_event_id not in self.used_event_ids
            and c.root_event_id in self.templates
        ]
        if available_chains and random.random() < 0.6:  # 60% chance to start chain
            chain = random.choice(available_chains)
            chain.current_event_id = chain.root_event_id
            self.active_chains.append(chain)
            template = self.templates[chain.root_event_id]
            self.used_event_ids.add(chain.root_event_id)
            return template.to_event(round_num)

        # Select standalone event
        candidates = list(self.templates.values())

        if exclude_used:
            candidates = [t for t in candidates if t.id not in self.used_event_ids]

        if category_filter:
            filtered = [t for t in candidates if t.category == category_filter]
            if filtered:
                candidates = filtered

        if not candidates:
            # Reset used events if we've exhausted the pool
            self.used_event_ids.clear()
            candidates = list(self.templates.values())

        if not candidates:
            return None

        # Weighted selection
        weights = [t.weight for t in candidates]
        selected = random.choices(candidates, weights=weights, k=1)[0]
        self.used_event_ids.add(selected.id)
        return selected.to_event(round_num)


class AIEventGenerator:
    """
    Placeholder for AI-powered event generation.
    In production, this would call an LLM API to generate contextual events.
    """

    PROMPT_TEMPLATE = """你是一个游戏事件设计师。当前游戏模式是「{mode}」。

当前局势:
- 回合: {round}/{max_rounds}
- 集体生命值: {collective_health}%
- 最近事件: {recent_events}
- 玩家行为趋势: {player_trends}
- 全局状态: {global_state}

请生成一个合理的后续事件，JSON格式:
{{
  "title": "事件标题",
  "description": "2-3句叙事描述",
  "category": "military/economic/social/natural/tech",
  "effects": {{ "效果键": "效果值" }},
  "collective_challenge": {{
    "description": "集体挑战描述",
    "resource_needed": "需要的资源类型",
    "threshold": 数值,
    "failure_penalty": "失败惩罚描述"
  }}
}}

要求:
1. 与当前局势逻辑相关
2. 会改变至少两种资源/指标的价值
3. 包含一个需要玩家集体应对的挑战
4. 叙事描述要有画面感和紧迫感"""

    def generate_prompt(self, game_state: dict) -> str:
        """Generate a prompt for the LLM based on current game state."""
        recent = game_state.get("events_history", [])[-3:]
        recent_titles = [e.get("title", "Unknown") for e in recent]

        return self.PROMPT_TEMPLATE.format(
            mode=game_state.get("mode", "unknown"),
            round=game_state.get("current_round", 0),
            max_rounds=game_state.get("max_rounds", 14),
            collective_health=game_state.get("collective_health", 100),
            recent_events=", ".join(recent_titles) if recent_titles else "无",
            player_trends=game_state.get("player_trends", "暂无数据"),
            global_state=json.dumps(
                game_state.get("global_state", {}), ensure_ascii=False, indent=2
            ),
        )

    def parse_response(self, response_text: str, round_num: int) -> dict | None:
        """Parse LLM response into an event dict."""
        try:
            # Try to find JSON in the response
            start = response_text.index("{")
            end = response_text.rindex("}") + 1
            event_data = json.loads(response_text[start:end])

            return {
                "id": f"ai_event_r{round_num}",
                "title": event_data.get("title", "AI Generated Event"),
                "description": event_data.get("description", ""),
                "category": event_data.get("category", "general"),
                "effects": event_data.get("effects", {}),
                "duration": event_data.get("duration", 1),
                "collective_challenge": event_data.get("collective_challenge"),
                "visibility": "public",
                "round": round_num,
                "source": "ai",
            }
        except (ValueError, json.JSONDecodeError):
            return None
