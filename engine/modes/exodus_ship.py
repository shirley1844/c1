"""
Mode 2: Exodus Ship (方舟号)

Players are faction leaders on a colony ship heading to a new world.
They share limited resources and must vote on allocation,
while pursuing their own hidden agendas.
"""

from __future__ import annotations

import random
from engine.core import GameEngine, GameConfig


# ── Ship Systems ───────────────────────────────────────────────────

SHIP_SYSTEMS = {
    "engine": {
        "name": "引擎",
        "description": "推进飞船前进",
        "maintenance_cost": {"energy": 10, "materials": 5},
        "health": 100,
        "failure_consequence": "航程延长，资源消耗增加",
    },
    "shield": {
        "name": "护盾",
        "description": "防御外部威胁",
        "maintenance_cost": {"energy": 8, "materials": 3},
        "health": 100,
        "failure_consequence": "太空灾害直接造成伤亡",
    },
    "ecology": {
        "name": "生态舱",
        "description": "产出食物和氧气",
        "maintenance_cost": {"energy": 5, "materials": 2},
        "health": 100,
        "failure_consequence": "食物产出下降，人口减少",
    },
    "comms": {
        "name": "通讯系统",
        "description": "探测前方路径",
        "maintenance_cost": {"energy": 3, "materials": 1},
        "health": 100,
        "failure_consequence": "无法预知危险，事件变差",
    },
    "medbay": {
        "name": "医疗舱",
        "description": "治疗伤病",
        "maintenance_cost": {"energy": 4, "materials": 2},
        "health": 100,
        "failure_consequence": "瘟疫蔓延，跨派系影响",
    },
}

# ── Factions ───────────────────────────────────────────────────────

FACTIONS = {
    "engineers": {
        "name": "工程师联盟",
        "description": "精通机械与维修的技术专家",
        "ability": "维修效率 +50%",
        "ability_effect": {"repair_bonus": 1.5},
        "starting_resources": {"energy": 30, "materials": 50, "food": 20},
        "population": 120,
    },
    "military": {
        "name": "军事守卫",
        "description": "训练有素的战士和安保人员",
        "ability": "战斗力 +50%",
        "ability_effect": {"combat_bonus": 1.5},
        "starting_resources": {"energy": 25, "materials": 30, "food": 25},
        "population": 100,
    },
    "science": {
        "name": "科学院",
        "description": "求知若渴的研究者和学者",
        "ability": "研究效率 +50%",
        "ability_effect": {"research_bonus": 1.5},
        "starting_resources": {"energy": 40, "materials": 20, "food": 20},
        "population": 80,
    },
    "merchants": {
        "name": "商会",
        "description": "精明的商人和资源调配专家",
        "ability": "资源交易无损耗",
        "ability_effect": {"trade_bonus": 1.0},
        "starting_resources": {"energy": 35, "materials": 35, "food": 30},
        "population": 90,
    },
    "freedom": {
        "name": "自由派",
        "description": "追求平等和自由的理想主义者",
        "ability": "人口增长 +50%",
        "ability_effect": {"growth_bonus": 1.5},
        "starting_resources": {"energy": 20, "materials": 20, "food": 40},
        "population": 150,
    },
}

HIDDEN_AGENDAS = [
    {"id": "control_core", "description": "控制飞船核心系统", "condition": "拥有最高影响力并维修贡献最多"},
    {"id": "military_rule", "description": "建立军事管制", "condition": "军事派系人口占比超过40%"},
    {"id": "secret_research", "description": "完成秘密实验", "condition": "连续3回合投资研究并保持高科技输出"},
    {"id": "monopoly", "description": "垄断新世界资源", "condition": "持有最多的材料和能源"},
    {"id": "revolution", "description": "推翻等级制度", "condition": "获得最高声望且3次提案获得多数通过"},
]


class ExodusShipEngine(GameEngine):
    """
    Exodus Ship game engine.
    
    Key mechanics:
    - Ship systems need maintenance (collective resources)
    - Voting on resource allocation each round
    - Hidden agendas for each player
    - Faction abilities and population dynamics
    """

    def __init__(self, config: GameConfig | None = None):
        if config is None:
            config = GameConfig(mode="exodus_ship", max_rounds=14, max_players=5)
        super().__init__(config)
        self.ship_systems: dict = {}
        self.voyage_progress: float = 0.0
        self.total_voyage: float = 100.0
        self.proposals: list[dict] = []
        self.vote_results: list[dict] = []

    # ── Player Management ──────────────────────────────────────────

    def _create_player_state(self, player_id: str, player_data: dict) -> dict:
        """Create a faction leader."""
        # Assign faction
        used_factions = {
            p.get("faction") for p in self.state.players.values()
        }
        available = [f for f in FACTIONS if f not in used_factions]
        faction_id = player_data.get("faction") or (random.choice(available) if available else "engineers")
        faction = FACTIONS.get(faction_id, FACTIONS["engineers"])

        # Assign hidden agenda
        agenda = random.choice(HIDDEN_AGENDAS)

        return {
            "id": player_id,
            "name": player_data.get("name", f"Leader_{player_id[:4]}"),
            "faction": faction_id,
            "faction_name": faction["name"],
            "population": faction["population"],
            "resources": faction["starting_resources"].copy(),
            "special_ability": faction["ability"],
            "ability_effect": faction["ability_effect"],
            "hidden_agenda": agenda["id"],
            "hidden_agenda_desc": agenda["description"],
            "hidden_agenda_progress": 0.0,
            "influence": 50.0,
            "morale": 70.0,
            "score": 0,
            "reputation": 50.0,
            "contribution_to_ship": 0.0,
        }

    # ── Global State ───────────────────────────────────────────────

    def _initialize_global_state(self):
        """Initialize ship state."""
        self.ship_systems = {
            sid: {**sdata, "health": 100}
            for sid, sdata in SHIP_SYSTEMS.items()
        }
        self.voyage_progress = 0.0

        self.state.global_state = {
            "ship_systems": {
                sid: {"name": s["name"], "health": s["health"]}
                for sid, s in self.ship_systems.items()
            },
            "voyage_progress": 0.0,
            "total_voyage": self.total_voyage,
            "total_population": sum(
                p.get("population", 0) for p in self.state.players.values()
            ),
            "shared_resources": {"energy": 50, "materials": 30, "food": 40},
            "crisis_level": 0,  # 0-100
        }

    def _create_default_events(self):
        """Built-in events for Exodus Ship mode."""
        from engine.event_system import EventTemplate

        events = [
            EventTemplate(
                id="solar_storm",
                title="太阳风暴",
                description="巨大的太阳风暴迎面袭来！护盾系统承受巨大压力。所有派系必须紧急转移能量到护盾。",
                category="natural",
                effects={
                    "shield": {"damage": 20},
                    "crisis_level": {"change": 15},
                },
                collective_challenge={
                    "description": "需要紧急转移能量加固护盾",
                    "resource": "energy",
                    "threshold": 40,
                    "failure_penalty": -20,
                    "success_bonus": 5,
                },
                weight=1.3,
            ),
            EventTemplate(
                id="mysterious_signal",
                title="神秘信号",
                description="通讯系统捕获到一段来自未知来源的信号。是友善的外星文明，还是致命的陷阱？",
                category="tech",
                effects={
                    "crisis_level": {"change": 5},
                },
                player_actions=[
                    {"id": "investigate", "label": "调查信号", "risk": 0.4, "reward": "可能发现新技术或资源"},
                    {"id": "ignore", "label": "忽略信号", "risk": 0.0, "reward": "无"},
                ],
                weight=1.0,
            ),
            EventTemplate(
                id="plague_on_ship",
                title="船内瘟疫",
                description="一种未知病毒在飞船中蔓延。医疗舱已满负荷运转，各派系人口面临威胁。",
                category="natural",
                effects={
                    "medbay": {"stress": 30},
                    "crisis_level": {"change": 20},
                    "population_loss": {"percent": 5},
                },
                collective_challenge={
                    "description": "需要食物和能量支持医疗舱",
                    "resource": "food",
                    "threshold": 35,
                    "failure_penalty": -15,
                },
                weight=1.1,
            ),
            EventTemplate(
                id="mutiny_threat",
                title="哗变威胁",
                description="士气最低的派系内部出现骚动。不满分子威胁要进行暴力抗议，要求更多资源分配。",
                category="social",
                effects={
                    "crisis_level": {"change": 25},
                },
                weight=1.0,
            ),
            EventTemplate(
                id="asteroid_field",
                title="小行星带",
                description="前方发现密集小行星带。绕行将消耗更多资源，穿越则考验护盾和引擎。",
                category="natural",
                effects={
                    "shield": {"damage": 10},
                    "engine": {"stress": 10},
                },
                player_actions=[
                    {"id": "detour", "label": "绕行", "cost": {"energy": 20}, "safe": True},
                    {"id": "traverse", "label": "穿越", "risk": 0.3, "potential_damage": 15},
                ],
                weight=1.2,
            ),
            EventTemplate(
                id="alien_contact",
                title="外星接触",
                description="飞船遭遇了一支外星舰队！它们似乎在等待我们的回应。这是第一次接触。",
                category="tech",
                effects={
                    "crisis_level": {"change": 30},
                },
                player_actions=[
                    {"id": "diplomacy", "label": "和平接触", "risk": 0.2, "reward": "贸易或技术交换"},
                    {"id": "defensive", "label": "防御姿态", "risk": 0.1, "reward": "安全但错失机会"},
                    {"id": "aggressive", "label": "先发制人", "risk": 0.5, "reward": "掠夺资源或触发战争"},
                ],
                weight=0.7,
            ),
            EventTemplate(
                id="engine_malfunction",
                title="引擎故障",
                description="主引擎出现严重故障！如果不及时修复，飞船将减速，航程延长。",
                category="tech",
                effects={
                    "engine": {"damage": 25},
                    "crisis_level": {"change": 15},
                },
                collective_challenge={
                    "description": "需要材料紧急修复引擎",
                    "resource": "materials",
                    "threshold": 30,
                    "failure_penalty": -10,
                },
                weight=1.0,
            ),
            EventTemplate(
                id="resource_cache",
                title="漂流补给舱",
                description="探测到一个漂浮在太空中的废弃补给舱！里面可能有珍贵资源。",
                category="economic",
                effects={
                    "crisis_level": {"change": -5},
                },
                player_actions=[
                    {"id": "salvage", "label": "派队打捞", "cost": {"energy": 5}, "reward": "随机资源"},
                ],
                weight=0.9,
            ),
            EventTemplate(
                id="morale_crisis",
                title="信仰危机",
                description="漫长的旅途让飞船上的人们开始质疑这次远征的意义。士气低落蔓延各个派系。",
                category="social",
                effects={
                    "morale_drop": {"all": 10},
                    "crisis_level": {"change": 10},
                },
                weight=0.8,
            ),
            EventTemplate(
                id="habitable_planet",
                title="宜居行星",
                description="扫描发现附近有一颗可能宜居的行星！是在这里停留还是继续前往原定目标？",
                category="tech",
                effects={
                    "crisis_level": {"change": -10},
                },
                player_actions=[
                    {"id": "stop", "label": "在此定居", "consequence": "提前结束航程但资源有限"},
                    {"id": "continue", "label": "继续前进", "consequence": "消耗更多资源但目标更好"},
                    {"id": "split", "label": "分一部分人留下", "consequence": "减少人口但保留退路"},
                ],
                weight=0.5,
            ),
        ]

        for evt in events:
            self.event_pool.add_template(evt)

    def __init_event_pool(self):
        from engine.event_system import EventPool
        self.event_pool = EventPool()
        self._create_default_events()

    # ── Event Processing ───────────────────────────────────────────

    def _generate_event(self) -> dict:
        """Generate event for the round."""
        if not hasattr(self, 'event_pool') or not self.event_pool.templates:
            from engine.event_system import EventPool
            self.event_pool = EventPool()
            self._create_default_events()

        event = self.event_pool.select_event(self.state.current_round)
        return event or {
            "id": f"calm_{self.state.current_round}",
            "title": "平静的航行",
            "description": "飞船平稳地穿越星际空间，一切正常运作。",
            "category": "general",
            "effects": {},
        }

    def _apply_event_effects(self, event: dict):
        """Apply event effects to ship systems and global state."""
        effects = event.get("effects", {})

        # System damage
        for system_id in SHIP_SYSTEMS:
            if system_id in effects:
                eff = effects[system_id]
                damage = eff.get("damage", 0)
                stress = eff.get("stress", 0)
                self.ship_systems[system_id]["health"] -= damage
                self.ship_systems[system_id]["health"] -= stress * 0.5
                self.ship_systems[system_id]["health"] = max(
                    0, self.ship_systems[system_id]["health"]
                )

        # Crisis level
        if "crisis_level" in effects:
            cl = effects["crisis_level"]
            current = self.state.global_state.get("crisis_level", 0)
            change = cl.get("change", 0)
            self.state.global_state["crisis_level"] = max(0, min(100, current + change))

        # Population loss
        if "population_loss" in effects:
            loss_pct = effects["population_loss"].get("percent", 0) / 100
            for pid, pdata in self.state.players.items():
                loss = int(pdata["population"] * loss_pct)
                pdata["population"] = max(10, pdata["population"] - loss)

        # Morale drop
        if "morale_drop" in effects:
            drop = effects["morale_drop"].get("all", 0)
            for pid, pdata in self.state.players.items():
                pdata["morale"] = max(0, pdata.get("morale", 70) - drop)

        # Store collective challenge
        if event.get("collective_challenge"):
            self.pending_challenge = event["collective_challenge"]
        else:
            self.pending_challenge = None

        # Update global state
        self.state.global_state["ship_systems"] = {
            sid: {"name": s["name"], "health": round(s["health"], 1)}
            for sid, s in self.ship_systems.items()
        }

    # ── Decision Processing ────────────────────────────────────────

    def _validate_decision(self, player_id: str, decision: dict) -> dict:
        """
        Validate faction leader decision.
        
        Decision format:
        {
            "allocation": {
                "to_ship": {"energy": 5, "materials": 3, "food": 2},  # Contribute to ship
                "to_self": {"energy": 0, "materials": 0, "food": 0},  # Keep for faction
            },
            "vote": "proposal_id",          # Vote on current proposal (if any)
            "action": "investigate",         # Response to event action (if any)
            "proposal": { ... },             # Optional: submit a proposal
        }
        """
        player = self.state.players.get(player_id)
        if not player:
            return {"valid": False, "error": "Player not found"}

        allocation = decision.get("allocation", {})
        to_ship = allocation.get("to_ship", {})

        # Check the player has enough resources to contribute
        for resource, amount in to_ship.items():
            available = player.get("resources", {}).get(resource, 0)
            if amount > available:
                return {
                    "valid": False,
                    "error": f"Not enough {resource}: have {available}, giving {amount}",
                }

        return {"valid": True}

    def _resolve_decisions(self) -> dict:
        """Resolve all decisions: allocations, votes, actions."""
        contributions: dict[str, float] = {}
        action_results = []

        for player_id, decision in self.state.round_decisions.items():
            player = self.state.players.get(player_id)
            if not player:
                continue

            # Process resource allocation
            allocation = decision.get("allocation", {})
            to_ship = allocation.get("to_ship", {})
            for resource, amount in to_ship.items():
                if amount > 0:
                    player["resources"][resource] = max(
                        0, player["resources"].get(resource, 0) - amount
                    )
                    shared = self.state.global_state.get("shared_resources", {})
                    shared[resource] = shared.get(resource, 0) + amount
                    contributions[resource] = contributions.get(resource, 0) + amount
                    player["contribution_to_ship"] = player.get("contribution_to_ship", 0) + amount
                    player["reputation"] = min(100, player.get("reputation", 50) + amount * 0.5)

            # Process event action
            action = decision.get("action")
            if action:
                action_result = self._resolve_action(player_id, action)
                action_results.append(action_result)

        # Ship system maintenance
        maintenance_report = self._perform_maintenance()

        # Advance voyage
        engine_health = self.ship_systems.get("engine", {}).get("health", 0)
        speed_factor = max(0.3, engine_health / 100)
        progress = 7.5 * speed_factor  # Base progress per round
        self.voyage_progress += progress
        self.state.global_state["voyage_progress"] = self.voyage_progress

        # Resource generation from ecology
        ecology_health = self.ship_systems.get("ecology", {}).get("health", 0)
        food_gen = int(10 * (ecology_health / 100))
        shared = self.state.global_state.get("shared_resources", {})
        shared["food"] = shared.get("food", 0) + food_gen

        return {
            "contributions": contributions,
            "maintenance": maintenance_report,
            "action_results": action_results,
            "voyage_progress": self.voyage_progress,
            "food_generated": food_gen,
        }

    def _resolve_action(self, player_id: str, action: str) -> dict:
        """Resolve a player's response to an event action."""
        # Simplified action resolution
        result = {
            "player": player_id,
            "action": action,
        }

        if action == "investigate":
            if random.random() < 0.6:  # 60% positive outcome
                bonus = random.choice(["energy", "materials", "food"])
                amount = random.randint(5, 20)
                player = self.state.players.get(player_id, {})
                player.get("resources", {})[bonus] = player.get("resources", {}).get(bonus, 0) + amount
                result["outcome"] = "success"
                result["reward"] = {bonus: amount}
            else:
                result["outcome"] = "failure"
                result["penalty"] = "Nothing found, wasted time"
        elif action == "diplomacy":
            if random.random() < 0.7:
                result["outcome"] = "success"
                result["reward"] = "Trade agreement established"
                self.state.global_state["crisis_level"] = max(
                    0, self.state.global_state.get("crisis_level", 0) - 15
                )
            else:
                result["outcome"] = "mixed"
                result["note"] = "Aliens were cautious but not hostile"
        elif action == "aggressive":
            if random.random() < 0.4:
                result["outcome"] = "success"
                result["reward"] = "Captured alien technology"
            else:
                result["outcome"] = "failure"
                result["penalty"] = "Aliens retaliated"
                self.state.global_state["crisis_level"] = min(
                    100, self.state.global_state.get("crisis_level", 0) + 30
                )

        return result

    def _perform_maintenance(self) -> dict:
        """Use shared resources to maintain ship systems."""
        shared = self.state.global_state.get("shared_resources", {})
        report = {}

        for sid, system in self.ship_systems.items():
            cost = SHIP_SYSTEMS[sid]["maintenance_cost"]
            can_maintain = True
            for resource, amount in cost.items():
                if shared.get(resource, 0) < amount:
                    can_maintain = False
                    break

            if can_maintain:
                for resource, amount in cost.items():
                    shared[resource] -= amount
                # Repair a bit
                system["health"] = min(100, system["health"] + 3)
                report[sid] = "maintained"
            else:
                # System degrades
                system["health"] = max(0, system["health"] - 5)
                report[sid] = "degrading"

        self.state.global_state["shared_resources"] = shared
        return report

    def _update_collective_health(self, resolution: dict):
        """Ship health is the average of all system healths."""
        avg_health = sum(
            s["health"] for s in self.ship_systems.values()
        ) / len(self.ship_systems)
        self.state.collective_health = round(avg_health, 1)

        # Check collective challenge
        if hasattr(self, 'pending_challenge') and self.pending_challenge:
            challenge = self.pending_challenge
            resource = challenge.get("resource", "")
            threshold = challenge.get("threshold", 0)
            contributed = resolution.get("contributions", {}).get(resource, 0)

            if contributed >= threshold:
                bonus = challenge.get("success_bonus", 5)
                for s in self.ship_systems.values():
                    s["health"] = min(100, s["health"] + bonus * 0.5)
                challenge["result"] = "passed"
            else:
                penalty = challenge.get("failure_penalty", -10)
                # Apply penalty to the relevant system
                for s in self.ship_systems.values():
                    s["health"] = max(0, s["health"] + penalty * 0.3)
                challenge["result"] = "failed"

            resolution["challenge_result"] = challenge
            self.pending_challenge = None

        # Check voyage completion
        if self.voyage_progress >= self.total_voyage:
            # Game ends successfully!
            pass

    def _settle_round(self, resolution: dict) -> dict:
        """End of round settlement."""
        player_scores = {}
        for pid, pdata in self.state.players.items():
            resource_value = sum(pdata.get("resources", {}).values())
            pop_value = pdata.get("population", 0) * 0.5
            contrib_value = pdata.get("contribution_to_ship", 0) * 0.3
            morale_factor = pdata.get("morale", 50) / 100

            score = (resource_value + pop_value + contrib_value) * morale_factor
            pdata["score"] = round(score, 2)
            player_scores[pid] = pdata["score"]

        return {
            "round": self.state.current_round,
            "resolution": resolution,
            "ship_systems": {
                sid: {"name": s["name"], "health": round(s["health"], 1)}
                for sid, s in self.ship_systems.items()
            },
            "voyage_progress": round(self.voyage_progress, 1),
            "collective_health": self.state.collective_health,
            "crisis_level": self.state.global_state.get("crisis_level", 0),
            "player_scores": player_scores,
        }

    def _compute_final_scores(self) -> dict[str, float]:
        """Compute final scores based on survival and faction strength."""
        scores = {}
        ship_survived = self.state.collective_health > 0
        arrived = self.voyage_progress >= self.total_voyage

        for pid, pdata in self.state.players.items():
            if not ship_survived:
                scores[pid] = 0
                continue

            base_score = pdata.get("score", 0)
            arrival_bonus = 500 if arrived else 0
            health_multiplier = self.state.collective_health / 100

            scores[pid] = round((base_score + arrival_bonus) * health_multiplier, 2)

        return scores

    def _get_public_state_summary(self) -> dict:
        return {
            "round": self.state.current_round,
            "max_rounds": self.state.config.max_rounds,
            "voyage_progress": round(self.voyage_progress, 1),
            "total_voyage": self.total_voyage,
            "ship_systems": {
                sid: {"name": s["name"], "health": round(s["health"], 1)}
                for sid, s in self.ship_systems.items()
            },
            "collective_health": self.state.collective_health,
            "crisis_level": self.state.global_state.get("crisis_level", 0),
            "shared_resources": self.state.global_state.get("shared_resources", {}),
            "factions": {
                pid: {
                    "name": pdata.get("faction_name", ""),
                    "population": pdata.get("population", 0),
                    "morale": pdata.get("morale", 50),
                }
                for pid, pdata in self.state.players.items()
            },
        }
