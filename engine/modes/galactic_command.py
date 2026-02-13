"""
Mode 3: Galactic Command (银河指挥官)

Players command fleets in a shared galaxy, deploying forces to defend
against external threats while competing for resources. Classic
free-rider problem meets area control strategy.
"""

from __future__ import annotations

import random
from engine.core import GameEngine, GameConfig


# ── Galaxy Map ─────────────────────────────────────────────────────

SECTORS = {
    # Frontline sectors (face external threats)
    "front_alpha": {
        "name": "前线-阿尔法",
        "type": "frontline",
        "threat_facing": True,
        "base_threat": 8,
        "resources_per_turn": {"minerals": 2, "energy": 1},
    },
    "front_beta": {
        "name": "前线-贝塔",
        "type": "frontline",
        "threat_facing": True,
        "base_threat": 6,
        "resources_per_turn": {"minerals": 1, "energy": 2},
    },
    "front_gamma": {
        "name": "前线-伽马",
        "type": "frontline",
        "threat_facing": True,
        "base_threat": 10,
        "resources_per_turn": {"minerals": 3, "energy": 0},
    },
    # Resource sectors (valuable but contested)
    "resource_1": {
        "name": "矿业星域-1",
        "type": "resource",
        "resources_per_turn": {"minerals": 8, "energy": 2},
    },
    "resource_2": {
        "name": "能源星域-2",
        "type": "resource",
        "resources_per_turn": {"minerals": 2, "energy": 8},
    },
    "resource_3": {
        "name": "科技星域-3",
        "type": "resource",
        "resources_per_turn": {"minerals": 4, "energy": 4, "tech_points": 3},
    },
    # Central hub
    "central": {
        "name": "中央星港",
        "type": "hub",
        "resources_per_turn": {"minerals": 3, "energy": 3},
        "provides_bonus": True,
    },
}

# Player base sectors are dynamically assigned
BASE_TEMPLATES = [
    {"name": "指挥部-{}", "type": "base", "resources_per_turn": {"minerals": 5, "energy": 5}},
]

# ── Tech Tree ──────────────────────────────────────────────────────

TECH_TREE = {
    "weapons": {
        "name": "武器系统",
        "levels": {
            1: {"cost": {"minerals": 10, "energy": 5}, "effect": "combat_power +20%"},
            2: {"cost": {"minerals": 20, "energy": 15}, "effect": "combat_power +50%"},
            3: {"cost": {"minerals": 40, "energy": 30}, "effect": "combat_power +100%"},
        },
    },
    "engines": {
        "name": "引擎技术",
        "levels": {
            1: {"cost": {"minerals": 5, "energy": 10}, "effect": "deployment_range +1"},
            2: {"cost": {"minerals": 15, "energy": 20}, "effect": "deployment_range +2"},
            3: {"cost": {"minerals": 30, "energy": 40}, "effect": "deployment_range +3"},
        },
    },
    "economy": {
        "name": "经济系统",
        "levels": {
            1: {"cost": {"minerals": 8, "energy": 8}, "effect": "resource_collection +25%"},
            2: {"cost": {"minerals": 18, "energy": 18}, "effect": "resource_collection +60%"},
            3: {"cost": {"minerals": 35, "energy": 35}, "effect": "resource_collection +100%"},
        },
    },
    "intelligence": {
        "name": "情报网络",
        "levels": {
            1: {"cost": {"minerals": 5, "energy": 5, "tech_points": 3}, "effect": "can see other deployments"},
            2: {"cost": {"minerals": 10, "energy": 10, "tech_points": 8}, "effect": "can see future threat hints"},
            3: {"cost": {"minerals": 20, "energy": 20, "tech_points": 15}, "effect": "can see event previews"},
        },
    },
    "shipyard": {
        "name": "造船厂",
        "levels": {
            1: {"cost": {"minerals": 15, "energy": 10}, "effect": "build 1 extra ship/round"},
            2: {"cost": {"minerals": 30, "energy": 25}, "effect": "build 2 extra ships/round"},
            3: {"cost": {"minerals": 50, "energy": 45}, "effect": "build 3 extra ships/round"},
        },
    },
}


class GalacticCommandEngine(GameEngine):
    """
    Galactic Command game engine.
    
    Key mechanics:
    - Fleet deployment across sectors (frontline defense vs resource gathering)
    - External threat that requires collective defense
    - Tech tree for long-term strategy
    - Territory control and resource competition
    """

    def __init__(self, config: GameConfig | None = None):
        if config is None:
            config = GameConfig(mode="galactic_command", max_rounds=14, max_players=6)
        super().__init__(config)

        self.sectors: dict = {}
        self.threat_level: float = 30.0    # Global external threat
        self.threat_direction: str = ""     # Which frontline is most threatened
        self.fallen_sectors: list[str] = []
        self.sector_control: dict[str, list[str]] = {}  # sector -> [player_ids with ships]

    # ── Player Management ──────────────────────────────────────────

    def _create_player_state(self, player_id: str, player_data: dict) -> dict:
        """Create a commander."""
        # Assign base sector
        base_id = f"base_{player_id[:4]}"
        idx = len(self.state.players) + 1
        base_name = f"指挥部-{idx}"

        return {
            "id": player_id,
            "name": player_data.get("name", f"Commander_{player_id[:4]}"),
            "fleet_total": 10,
            "fleet_deployed": {},          # sector_id -> ship_count
            "fleet_reserve": 10,
            "resources": {"minerals": 30, "energy": 30, "tech_points": 0},
            "tech_level": {t: 0 for t in TECH_TREE},
            "territories": [base_id],
            "defense_contribution": 0.0,
            "base_sector": base_id,
            "score": 0,
            "reputation": 50.0,
            "ships_built_this_round": 0,
        }

    # ── Global State ───────────────────────────────────────────────

    def _initialize_global_state(self):
        """Initialize the galaxy."""
        self.sectors = {}

        # Add map sectors
        for sid, sdata in SECTORS.items():
            self.sectors[sid] = {
                **sdata,
                "ships_present": {},  # player_id -> count
                "controlled_by": None,
                "threat": sdata.get("base_threat", 0),
            }

        # Add player base sectors
        for pid, pdata in self.state.players.items():
            base_id = pdata["base_sector"]
            self.sectors[base_id] = {
                "name": f"指挥部-{pid[:4]}",
                "type": "base",
                "resources_per_turn": {"minerals": 5, "energy": 5},
                "ships_present": {pid: pdata["fleet_reserve"]},
                "controlled_by": pid,
                "threat": 0,
                "owner": pid,
            }

        # Set initial threat direction
        frontlines = [sid for sid, s in self.sectors.items() if s.get("threat_facing")]
        self.threat_direction = random.choice(frontlines) if frontlines else ""

        self.state.global_state = {
            "threat_level": self.threat_level,
            "threat_direction": self.threat_direction,
            "fallen_sectors": [],
            "round_threat_damage": 0,
        }

    def _create_default_events(self):
        """Built-in events for Galactic Command."""
        from engine.event_system import EventTemplate

        events = [
            EventTemplate(
                id="swarm_attack_alpha",
                title="虫族入侵波 - 阿尔法方向",
                description="大规模虫族舰队从阿尔法方向涌入！前线防御面临严峻考验。",
                category="military",
                effects={
                    "threat_level": {"change": 20},
                    "threat_direction": "front_alpha",
                    "front_alpha": {"threat_boost": 15},
                },
                collective_challenge={
                    "description": "前线-阿尔法需要至少15艘战舰防御",
                    "sector": "front_alpha",
                    "ships_needed": 15,
                    "failure_penalty": "sector_falls",
                },
                weight=1.3,
            ),
            EventTemplate(
                id="swarm_attack_beta",
                title="虫族入侵波 - 贝塔方向",
                description="虫族侦察部队大举进攻贝塔防线！我方防御力量亟需增援。",
                category="military",
                effects={
                    "threat_level": {"change": 15},
                    "threat_direction": "front_beta",
                    "front_beta": {"threat_boost": 12},
                },
                collective_challenge={
                    "description": "前线-贝塔需要至少12艘战舰防御",
                    "sector": "front_beta",
                    "ships_needed": 12,
                    "failure_penalty": "sector_falls",
                },
                weight=1.2,
            ),
            EventTemplate(
                id="supernova_warning",
                title="超新星预警",
                description="科技星域-3附近的恒星即将超新星爆发！该区域暂时不可用，但爆发后将产出翻倍。",
                category="natural",
                effects={
                    "resource_3": {"unavailable": 2, "post_bonus": 2.0},
                    "threat_level": {"change": -5},
                },
                weight=0.8,
            ),
            EventTemplate(
                id="rebel_uprising",
                title="叛军起义",
                description="后方星域爆发叛乱！部分防御力量被牵制，需要分兵平叛。",
                category="social",
                effects={
                    "threat_level": {"change": 10},
                    "rear_threat": True,
                },
                collective_challenge={
                    "description": "需要至少8艘战舰平叛",
                    "sector": "central",
                    "ships_needed": 8,
                    "failure_penalty": "resource_loss",
                },
                weight=1.0,
            ),
            EventTemplate(
                id="federal_reinforcement",
                title="联邦增援",
                description="联邦总部派出增援舰队！但增援有限，各指挥官需投票决定分配。",
                category="social",
                effects={
                    "threat_level": {"change": -10},
                    "reinforcement": 6,  # 6 extra ships to distribute
                },
                weight=0.9,
            ),
            EventTemplate(
                id="wormhole_discovery",
                title="虫洞发现",
                description="探测到一个稳定虫洞！通向未知区域，可能蕴含丰富资源和未知危险。",
                category="tech",
                effects={
                    "new_sector": {
                        "id": "wormhole_zone",
                        "name": "虫洞空间",
                        "type": "resource",
                        "resources_per_turn": {"minerals": 10, "energy": 10, "tech_points": 5},
                        "threat": 8,
                    },
                },
                weight=0.6,
            ),
            EventTemplate(
                id="arms_race",
                title="军备竞赛",
                description="各方势力加速军事研发。科技投入回报翻倍，但外部威胁也在增长。",
                category="tech",
                effects={
                    "threat_level": {"change": 10},
                    "tech_bonus": 2.0,
                },
                weight=0.8,
            ),
            EventTemplate(
                id="peace_overture",
                title="虫族求和",
                description="虫族通过外交渠道发出和平信号。前线压力暂时减轻，但是否真心？",
                category="social",
                effects={
                    "threat_level": {"change": -20},
                    "tension_uncertain": True,
                },
                weight=0.7,
            ),
            EventTemplate(
                id="resource_boom",
                title="资源大发现",
                description="矿业星域-1发现超级矿脉！该区域资源产出翻倍。",
                category="economic",
                effects={
                    "resource_1": {"output_bonus": 2.0},
                    "threat_level": {"change": 5},  # Attracts attention
                },
                weight=0.8,
            ),
            EventTemplate(
                id="stealth_attack",
                title="隐形偷袭",
                description="虫族隐形部队绕过前线，直接袭击了中央星港！",
                category="military",
                effects={
                    "threat_level": {"change": 15},
                    "central": {"under_attack": True, "threat_boost": 10},
                },
                collective_challenge={
                    "description": "中央星港需要10艘战舰紧急防御",
                    "sector": "central",
                    "ships_needed": 10,
                    "failure_penalty": "hub_damaged",
                },
                weight=0.7,
            ),
        ]

        for evt in events:
            self.event_pool.add_template(evt)

    # ── Event Processing ───────────────────────────────────────────

    def _generate_event(self) -> dict:
        if not hasattr(self, 'event_pool') or not self.event_pool.templates:
            from engine.event_system import EventPool
            self.event_pool = EventPool()
            self._create_default_events()

        event = self.event_pool.select_event(self.state.current_round)
        return event or {
            "id": f"patrol_{self.state.current_round}",
            "title": "常规巡逻",
            "description": "银河边境相对平静。各指挥官按计划推进部署。",
            "category": "military",
            "effects": {},
        }

    def _apply_event_effects(self, event: dict):
        """Apply event effects to galaxy state."""
        effects = event.get("effects", {})

        # Threat level
        if "threat_level" in effects:
            tl = effects["threat_level"]
            change = tl.get("change", 0) if isinstance(tl, dict) else 0
            self.threat_level = max(0, min(100, self.threat_level + change))

        # Threat direction
        if "threat_direction" in effects:
            self.threat_direction = effects["threat_direction"]

        # Sector-specific effects
        for sector_id in list(self.sectors.keys()):
            if sector_id in effects:
                eff = effects[sector_id]
                if isinstance(eff, dict):
                    # Threat boost
                    if "threat_boost" in eff:
                        self.sectors[sector_id]["threat"] = self.sectors[sector_id].get("threat", 0) + eff["threat_boost"]
                    # Output bonus
                    if "output_bonus" in eff:
                        base_res = self.sectors[sector_id].get("resources_per_turn", {})
                        for r in base_res:
                            base_res[r] = int(base_res[r] * eff["output_bonus"])

        # New sector from wormhole
        if "new_sector" in effects:
            ns = effects["new_sector"]
            sid = ns["id"]
            if sid not in self.sectors:
                self.sectors[sid] = {
                    "name": ns["name"],
                    "type": ns["type"],
                    "resources_per_turn": ns.get("resources_per_turn", {}),
                    "ships_present": {},
                    "controlled_by": None,
                    "threat": ns.get("threat", 0),
                }

        # Reinforcements
        if "reinforcement" in effects:
            self.state.global_state["pending_reinforcement"] = effects["reinforcement"]

        # Update global state
        self.state.global_state["threat_level"] = self.threat_level
        self.state.global_state["threat_direction"] = self.threat_direction

        # Pending challenge
        if event.get("collective_challenge"):
            self.pending_challenge = event["collective_challenge"]
        else:
            self.pending_challenge = getattr(self, 'pending_challenge', None)

    # ── Decision Processing ────────────────────────────────────────

    def _validate_decision(self, player_id: str, decision: dict) -> dict:
        """
        Validate a commander's decision.
        
        Decision format:
        {
            "deployments": {
                "front_alpha": 3,
                "resource_1": 4,
            },
            "recall": ["front_beta"],  # Recall all ships from these sectors
            "build_ships": 2,          # Build new ships (costs resources)
            "research": "weapons",     # Tech to research
        }
        """
        player = self.state.players.get(player_id)
        if not player:
            return {"valid": False, "error": "Player not found"}

        deployments = decision.get("deployments", {})
        recall = decision.get("recall", [])
        build = decision.get("build_ships", 0)

        # Calculate available ships after recalls
        available = player.get("fleet_reserve", 0)
        for sector_id in recall:
            deployed_in_sector = player.get("fleet_deployed", {}).get(sector_id, 0)
            available += deployed_in_sector

        # Check total deployment doesn't exceed available
        total_deploying = sum(deployments.values())
        if total_deploying > available:
            return {
                "valid": False,
                "error": f"Not enough ships: available {available}, deploying {total_deploying}",
            }

        # Check sectors exist
        for sid in deployments:
            if sid not in self.sectors and sid != player.get("base_sector"):
                return {"valid": False, "error": f"Unknown sector: {sid}"}

        # Check build cost
        if build > 0:
            cost_minerals = build * 8
            cost_energy = build * 5
            if player["resources"].get("minerals", 0) < cost_minerals:
                return {"valid": False, "error": "Not enough minerals to build ships"}
            if player["resources"].get("energy", 0) < cost_energy:
                return {"valid": False, "error": "Not enough energy to build ships"}

        return {"valid": True}

    def _resolve_decisions(self) -> dict:
        """Resolve fleet deployments, building, and combat."""
        deployment_log = []
        build_log = []
        combat_results = {}

        for player_id, decision in self.state.round_decisions.items():
            player = self.state.players.get(player_id)
            if not player:
                continue

            # Process recalls
            for sector_id in decision.get("recall", []):
                recalled = player.get("fleet_deployed", {}).pop(sector_id, 0)
                player["fleet_reserve"] = player.get("fleet_reserve", 0) + recalled
                if sector_id in self.sectors:
                    ships_in_sector = self.sectors[sector_id].get("ships_present", {})
                    ships_in_sector.pop(player_id, None)

            # Process ship building
            build_count = decision.get("build_ships", 0)
            if build_count > 0:
                # Max build based on tech
                shipyard_level = player.get("tech_level", {}).get("shipyard", 0)
                max_build = 1 + shipyard_level  # Base 1 + tech bonus
                build_count = min(build_count, max_build)

                cost_m = build_count * 8
                cost_e = build_count * 5
                if (player["resources"].get("minerals", 0) >= cost_m
                        and player["resources"].get("energy", 0) >= cost_e):
                    player["resources"]["minerals"] -= cost_m
                    player["resources"]["energy"] -= cost_e
                    player["fleet_total"] += build_count
                    player["fleet_reserve"] += build_count
                    build_log.append({
                        "player": player_id,
                        "ships_built": build_count,
                    })

            # Process deployments
            for sector_id, count in decision.get("deployments", {}).items():
                if count <= 0:
                    continue
                if player.get("fleet_reserve", 0) < count:
                    count = player["fleet_reserve"]

                player["fleet_reserve"] -= count
                player.setdefault("fleet_deployed", {})[sector_id] = (
                    player.get("fleet_deployed", {}).get(sector_id, 0) + count
                )

                if sector_id in self.sectors:
                    ships = self.sectors[sector_id].setdefault("ships_present", {})
                    ships[player_id] = ships.get(player_id, 0) + count

                deployment_log.append({
                    "player": player_id,
                    "sector": sector_id,
                    "ships": count,
                })

            # Process research
            research = decision.get("research")
            if research and research in TECH_TREE:
                current_level = player.get("tech_level", {}).get(research, 0)
                next_level = current_level + 1
                if next_level in TECH_TREE[research]["levels"]:
                    cost = TECH_TREE[research]["levels"][next_level]["cost"]
                    can_afford = all(
                        player["resources"].get(r, 0) >= amt
                        for r, amt in cost.items()
                    )
                    if can_afford:
                        for r, amt in cost.items():
                            player["resources"][r] -= amt
                        player["tech_level"][research] = next_level

        # Resolve combat at frontlines
        combat_results = self._resolve_combat()

        # Collect resources from controlled sectors
        resource_collection = self._collect_resources()

        return {
            "deployments": deployment_log,
            "builds": build_log,
            "combat": combat_results,
            "resources_collected": resource_collection,
        }

    def _resolve_combat(self) -> dict:
        """Resolve combat at threatened sectors."""
        results = {}

        for sector_id, sector in self.sectors.items():
            threat = sector.get("threat", 0)
            if threat <= 0:
                continue

            # Calculate defense
            ships_present = sector.get("ships_present", {})
            total_defense = 0
            for pid, count in ships_present.items():
                player = self.state.players.get(pid, {})
                weapons_level = player.get("tech_level", {}).get("weapons", 0)
                combat_multiplier = 1 + weapons_level * 0.2
                total_defense += count * combat_multiplier

            # Combat resolution
            if total_defense >= threat:
                # Defense successful
                excess = total_defense - threat
                results[sector_id] = {
                    "result": "defended",
                    "defense": round(total_defense, 1),
                    "threat": threat,
                    "losses": max(0, int(threat * 0.1)),  # Some losses even in victory
                }
                # Distribute defense contribution
                for pid, count in ships_present.items():
                    player = self.state.players.get(pid, {})
                    contribution = count / max(1, sum(ships_present.values())) * threat
                    player["defense_contribution"] = player.get("defense_contribution", 0) + contribution
                    player["reputation"] = min(100, player.get("reputation", 50) + contribution * 0.5)

                # Reduce threat after successful defense
                sector["threat"] = max(0, threat - total_defense * 0.3)
            else:
                # Defense failed
                results[sector_id] = {
                    "result": "breached",
                    "defense": round(total_defense, 1),
                    "threat": threat,
                    "damage": "sector compromised",
                }
                # Sector falls if frontline
                if sector.get("type") == "frontline" or sector.get("threat_facing"):
                    self.fallen_sectors.append(sector_id)
                    self.state.global_state["fallen_sectors"] = self.fallen_sectors

                # Ship losses
                for pid in list(ships_present.keys()):
                    losses = max(1, ships_present[pid] // 2)
                    ships_present[pid] = max(0, ships_present[pid] - losses)
                    player = self.state.players.get(pid, {})
                    player["fleet_total"] = max(0, player.get("fleet_total", 0) - losses)
                    deployed = player.get("fleet_deployed", {})
                    deployed[sector_id] = max(0, deployed.get(sector_id, 0) - losses)

        return results

    def _collect_resources(self) -> dict:
        """Collect resources from sectors where players have ships."""
        collection = {}

        for sector_id, sector in self.sectors.items():
            if sector_id in self.fallen_sectors:
                continue

            resources = sector.get("resources_per_turn", {})
            ships_present = sector.get("ships_present", {})
            total_ships = sum(ships_present.values())

            if total_ships == 0:
                continue

            for pid, count in ships_present.items():
                player = self.state.players.get(pid)
                if not player:
                    continue

                # Share proportional to ships present
                share = count / total_ships
                econ_level = player.get("tech_level", {}).get("economy", 0)
                econ_bonus = 1 + econ_level * 0.25

                collected = {}
                for res, amount in resources.items():
                    gained = round(amount * share * econ_bonus, 1)
                    player["resources"][res] = player["resources"].get(res, 0) + gained
                    collected[res] = gained

                collection[f"{pid}@{sector_id}"] = collected

        return collection

    def _update_collective_health(self, resolution: dict):
        """Collective health based on frontline defense and threat level."""
        # Base threat damage
        threat_damage = self.threat_level * 0.1

        # Fallen sectors increase damage
        threat_damage += len(self.fallen_sectors) * 5

        # Successful defenses reduce damage
        combat = resolution.get("combat", {})
        successful_defenses = sum(
            1 for r in combat.values() if r.get("result") == "defended"
        )
        threat_damage -= successful_defenses * 3

        threat_damage = max(0, threat_damage)
        self.state.collective_health -= threat_damage
        self.state.collective_health = max(0, min(100, self.state.collective_health))

        self.state.global_state["round_threat_damage"] = round(threat_damage, 1)

        # Check collective challenge
        if hasattr(self, 'pending_challenge') and self.pending_challenge:
            challenge = self.pending_challenge
            sector_id = challenge.get("sector", "")
            ships_needed = challenge.get("ships_needed", 0)

            ships_in_sector = sum(
                self.sectors.get(sector_id, {}).get("ships_present", {}).values()
            )

            if ships_in_sector >= ships_needed:
                challenge["result"] = "passed"
                self.state.collective_health = min(100, self.state.collective_health + 5)
            else:
                challenge["result"] = "failed"
                penalty = challenge.get("failure_penalty", "")
                if penalty == "sector_falls" and sector_id not in self.fallen_sectors:
                    self.fallen_sectors.append(sector_id)
                elif penalty == "hub_damaged":
                    self.state.collective_health -= 10
                elif penalty == "resource_loss":
                    for pid, pdata in self.state.players.items():
                        for res in pdata.get("resources", {}):
                            pdata["resources"][res] *= 0.8

            resolution["challenge_result"] = challenge
            self.pending_challenge = None

        # Natural threat decay
        self.threat_level = max(0, self.threat_level - 2)

        # Threat grows each round (escalation)
        escalation = self.state.current_round * 0.5
        self.threat_level += escalation

        # Reset sector threats partially
        for sector in self.sectors.values():
            sector["threat"] = max(0, sector.get("threat", 0) * 0.7)

    def _settle_round(self, resolution: dict) -> dict:
        """End of round settlement."""
        player_scores = {}
        for pid, pdata in self.state.players.items():
            territory_value = len(pdata.get("territories", [])) * 50
            fleet_value = pdata.get("fleet_total", 0) * 10
            resource_value = sum(pdata.get("resources", {}).values())
            defense_value = pdata.get("defense_contribution", 0) * 5

            score = territory_value + fleet_value + resource_value + defense_value
            pdata["score"] = round(score, 2)
            player_scores[pid] = score

        return {
            "round": self.state.current_round,
            "resolution": resolution,
            "threat_level": round(self.threat_level, 1),
            "collective_health": round(self.state.collective_health, 1),
            "fallen_sectors": self.fallen_sectors,
            "player_scores": player_scores,
        }

    def _compute_final_scores(self) -> dict[str, float]:
        """Final scoring."""
        scores = {}
        for pid, pdata in self.state.players.items():
            if self.state.collective_health <= 0:
                scores[pid] = 0
                continue

            base_score = pdata.get("score", 0)
            defense_bonus = pdata.get("defense_contribution", 0) * 2
            health_mult = self.state.collective_health / 100
            scores[pid] = round((base_score + defense_bonus) * health_mult, 2)

        return scores

    def _get_public_state_summary(self) -> dict:
        return {
            "round": self.state.current_round,
            "max_rounds": self.state.config.max_rounds,
            "threat_level": round(self.threat_level, 1),
            "threat_direction": self.threat_direction,
            "collective_health": round(self.state.collective_health, 1),
            "fallen_sectors": self.fallen_sectors,
            "sectors": {
                sid: {
                    "name": s["name"],
                    "type": s.get("type", ""),
                    "threat": s.get("threat", 0),
                    "total_ships": sum(s.get("ships_present", {}).values()),
                }
                for sid, s in self.sectors.items()
                if s.get("type") != "base"  # Don't reveal base details
            },
        }
