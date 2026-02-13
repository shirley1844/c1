"""
Mode 1: Star Trade Wars (星际贸易战争)

Players are traders on a space station, buying and selling commodities
whose values fluctuate based on narrative events. Individual greed
vs. collective survival creates a natural prisoner's dilemma.
"""

from __future__ import annotations

import random
from pathlib import Path

from engine.core import GameEngine, GameConfig
from engine.player import TraderPlayer
from engine.event_system import EventPool


# ── Commodity Definitions ──────────────────────────────────────────

COMMODITIES = {
    "military_materials": {
        "name": "军工原料",
        "name_en": "Military Materials",
        "base_price": 100,
        "volatility": 0.3,      # Price swing intensity
        "description": "钛合金、等离子核心等舰船建造原料",
        "war_sensitivity": 1.5,  # How much war events affect price
        "peace_sensitivity": -0.8,
    },
    "civilian_supplies": {
        "name": "民生物资",
        "name_en": "Civilian Supplies",
        "base_price": 50,
        "volatility": 0.2,
        "description": "食物、医疗包、生活必需品",
        "war_sensitivity": 0.5,
        "peace_sensitivity": 0.3,
    },
    "tech_components": {
        "name": "科技组件",
        "name_en": "Tech Components",
        "base_price": 200,
        "volatility": 0.4,
        "description": "量子芯片、AI核心等高科技零件",
        "war_sensitivity": 0.8,
        "peace_sensitivity": 0.5,
    },
    "luxury_goods": {
        "name": "奢侈品",
        "name_en": "Luxury Goods",
        "base_price": 150,
        "volatility": 0.5,
        "description": "稀有矿石、艺术品、异星收藏品",
        "war_sensitivity": -1.0,
        "peace_sensitivity": 1.2,
    },
    "intelligence": {
        "name": "情报",
        "name_en": "Intelligence",
        "base_price": 300,
        "volatility": 0.6,
        "description": "间谍数据、星图、军事情报",
        "war_sensitivity": 1.2,
        "peace_sensitivity": -0.5,
    },
}

# ── Station Mechanics ──────────────────────────────────────────────

STATION_INITIAL_HEALTH = 100.0
STATION_MAINTENANCE_COST_PER_ROUND = 5.0
STATION_DAMAGE_THRESHOLDS = {
    80: "轻微损伤 — 仓储容量-10%",
    60: "中度损伤 — 交易税+10%",
    40: "严重损伤 — 部分商品无法交易",
    20: "濒临毁灭 — 所有商品贬值50%",
    0:  "空间站被摧毁 — 全员失败",
}


class StarTradeEngine(GameEngine):
    """
    Star Trade Wars game engine.
    
    Key mechanics:
    - Commodity market with event-driven prices
    - Station health as collective survival metric
    - Tax system funding station maintenance
    - Collective challenges requiring resource contribution
    """

    def __init__(self, config: GameConfig | None = None):
        if config is None:
            config = GameConfig(mode="star_trade", max_rounds=14)
        super().__init__(config)

        self.event_pool = EventPool()
        self.market_prices: dict[str, float] = {}
        self.market_history: list[dict[str, float]] = []
        self.supply_demand: dict[str, dict] = {}  # Track supply/demand per commodity
        self.tax_rate: float = 0.05  # 5% transaction tax
        self.station_fund: float = 0.0
        self.pending_challenge: dict | None = None

    # ── Player Management ──────────────────────────────────────────

    def _create_player_state(self, player_id: str, player_data: dict) -> dict:
        """Create a new trader player."""
        player = TraderPlayer(
            player_id=player_id,
            name=player_data.get("name", f"Trader_{player_id[:4]}"),
            credits=10000.0,
            warehouse_capacity=100,
        )
        return player.to_dict()

    # ── Global State ───────────────────────────────────────────────

    def _initialize_global_state(self):
        """Initialize the market and station."""
        # Initialize market prices
        self.market_prices = {
            cid: info["base_price"] for cid, info in COMMODITIES.items()
        }
        self.market_history = [self.market_prices.copy()]

        # Initialize supply/demand tracking
        self.supply_demand = {
            cid: {"supply": 100, "demand": 100, "volume": 0}
            for cid in COMMODITIES
        }

        # Store in global state
        self.state.global_state = {
            "market_prices": self.market_prices.copy(),
            "station_fund": 0.0,
            "tax_rate": self.tax_rate,
            "tension_level": 50,  # 0=deep peace, 100=total war
            "active_modifiers": [],
        }

    def _load_events(self, events_path: str | Path | None = None):
        """Load events from JSON file."""
        if events_path:
            self.event_pool.load_from_json(events_path)
        else:
            # Load default events
            default_path = Path(__file__).parent.parent.parent / "data" / "events" / "star_trade_events.json"
            if default_path.exists():
                self.event_pool.load_from_json(default_path)
            else:
                self._create_default_events()

    def _create_default_events(self):
        """Create built-in default events."""
        from engine.event_system import EventTemplate

        default_events = [
            EventTemplate(
                id="border_skirmish",
                title="边境冲突",
                description="第七舰队与虫族侦察部队在外围星域发生交火。局势骤然紧张，军方已进入二级战备。",
                category="military",
                effects={
                    "tension_level": {"change": 20},
                    "military_materials": {"demand_modifier": 1.4},
                    "luxury_goods": {"demand_modifier": 0.7},
                    "civilian_supplies": {"demand_modifier": 1.1},
                },
                collective_challenge={
                    "description": "空间站需要军工原料加固防御",
                    "resource": "military_materials",
                    "threshold": 30,
                    "failure_penalty": -10,
                },
                tags=["war", "early"],
                weight=1.5,
            ),
            EventTemplate(
                id="peace_summit",
                title="和平峰会",
                description="银河联邦与虫族代表同意在中立区举行和平会谈。市场对和平前景谨慎乐观。",
                category="social",
                effects={
                    "tension_level": {"change": -25},
                    "luxury_goods": {"demand_modifier": 1.5},
                    "military_materials": {"demand_modifier": 0.6},
                    "intelligence": {"demand_modifier": 0.8},
                },
                tags=["peace"],
                weight=1.0,
            ),
            EventTemplate(
                id="refugee_wave",
                title="难民潮",
                description="数万名来自边境星系的难民涌入空间站，民生物资需求激增。人道主义危机正在酝酿。",
                category="social",
                effects={
                    "civilian_supplies": {"demand_modifier": 2.0},
                    "luxury_goods": {"demand_modifier": 0.5},
                    "tension_level": {"change": 10},
                },
                collective_challenge={
                    "description": "需要民生物资安置难民，否则暴乱",
                    "resource": "civilian_supplies",
                    "threshold": 40,
                    "failure_penalty": -15,
                },
                tags=["humanitarian"],
                weight=1.2,
            ),
            EventTemplate(
                id="tech_breakthrough",
                title="科技突破",
                description="联邦科学院宣布在量子通讯领域取得重大突破，相关科技组件需求暴涨。",
                category="tech",
                effects={
                    "tech_components": {"demand_modifier": 1.8},
                    "intelligence": {"demand_modifier": 1.3},
                    "tension_level": {"change": 5},
                },
                tags=["tech", "positive"],
                weight=1.0,
            ),
            EventTemplate(
                id="pirate_raid",
                title="海盗袭击",
                description="一支海盗舰队突袭了空间站附近的贸易航线。多艘货船被劫，供应链受到冲击。",
                category="military",
                effects={
                    "military_materials": {"demand_modifier": 1.2},
                    "civilian_supplies": {"demand_modifier": 1.3},
                    "intelligence": {"demand_modifier": 1.5},
                    "tension_level": {"change": 15},
                },
                collective_challenge={
                    "description": "需要军工原料修复防御系统",
                    "resource": "military_materials",
                    "threshold": 20,
                    "failure_penalty": -8,
                },
                tags=["military", "pirate"],
                weight=1.3,
            ),
            EventTemplate(
                id="trade_festival",
                title="星际贸易节",
                description="一年一度的星际贸易节开幕！各星系商人齐聚，交易量翻倍，奢侈品市场火爆。",
                category="economic",
                effects={
                    "luxury_goods": {"demand_modifier": 2.0},
                    "tech_components": {"demand_modifier": 1.2},
                    "tension_level": {"change": -10},
                },
                tags=["economic", "positive"],
                weight=0.8,
            ),
            EventTemplate(
                id="plague_outbreak",
                title="太空瘟疫",
                description="一种未知病毒在空间站蔓延。医疗舱超负荷运转，民生物资告急。",
                category="natural",
                effects={
                    "civilian_supplies": {"demand_modifier": 2.5},
                    "luxury_goods": {"demand_modifier": 0.3},
                    "tech_components": {"demand_modifier": 1.2},
                    "tension_level": {"change": 15},
                },
                collective_challenge={
                    "description": "需要民生物资控制疫情",
                    "resource": "civilian_supplies",
                    "threshold": 50,
                    "failure_penalty": -20,
                },
                tags=["natural", "crisis"],
                weight=0.9,
            ),
            EventTemplate(
                id="full_scale_war",
                title="全面战争爆发",
                description="谈判破裂！虫族大举入侵！所有军事力量进入最高战备状态。这将是一场决定文明存亡的战争。",
                category="military",
                effects={
                    "tension_level": {"set": 95},
                    "military_materials": {"demand_modifier": 3.0},
                    "luxury_goods": {"demand_modifier": 0.2},
                    "civilian_supplies": {"demand_modifier": 1.5},
                    "intelligence": {"demand_modifier": 2.0},
                },
                collective_challenge={
                    "description": "空间站面临虫族攻击，需要大量军工原料",
                    "resource": "military_materials",
                    "threshold": 80,
                    "failure_penalty": -30,
                },
                tags=["war", "critical"],
                weight=0.5,
            ),
            EventTemplate(
                id="golden_age",
                title="黄金时代",
                description="银河联邦进入了罕见的繁荣期。贸易畅通无阻，科技飞速发展，市民安居乐业。",
                category="economic",
                effects={
                    "tension_level": {"set": 15},
                    "luxury_goods": {"demand_modifier": 1.8},
                    "tech_components": {"demand_modifier": 1.5},
                    "military_materials": {"demand_modifier": 0.5},
                    "civilian_supplies": {"demand_modifier": 0.8},
                },
                tags=["peace", "positive"],
                weight=0.6,
            ),
            EventTemplate(
                id="spy_scandal",
                title="间谍丑闻",
                description="联邦情报局内部爆出重大间谍事件。信任危机蔓延，情报市场动荡。",
                category="social",
                effects={
                    "intelligence": {"demand_modifier": 2.5},
                    "tension_level": {"change": 20},
                    "tech_components": {"demand_modifier": 1.3},
                },
                tags=["espionage"],
                weight=0.8,
            ),
            EventTemplate(
                id="resource_discovery",
                title="稀有矿脉发现",
                description="探矿队在附近小行星带发现了丰富的稀有矿脉！奢侈品原料供应大增。",
                category="economic",
                effects={
                    "luxury_goods": {"demand_modifier": 0.6, "supply_boost": 50},
                    "tech_components": {"demand_modifier": 1.1},
                    "tension_level": {"change": -5},
                },
                tags=["economic", "discovery"],
                weight=0.7,
            ),
            EventTemplate(
                id="arms_embargo",
                title="军火禁运",
                description="银河联邦议会通过军火禁运法案，军工原料贸易受到严格限制。",
                category="social",
                effects={
                    "military_materials": {"demand_modifier": 0.4, "trade_restricted": True},
                    "tension_level": {"change": -15},
                    "luxury_goods": {"demand_modifier": 1.2},
                },
                tags=["political", "restriction"],
                weight=0.7,
            ),
        ]

        for evt in default_events:
            self.event_pool.add_template(evt)

    # ── Event Processing ───────────────────────────────────────────

    def _generate_event(self) -> dict:
        """Generate the next event for the round."""
        if not self.event_pool.templates:
            self._create_default_events()

        event = self.event_pool.select_event(
            self.state.current_round,
            game_state=self.state.global_state,
        )
        return event or {
            "id": f"filler_{self.state.current_round}",
            "title": "平静的一天",
            "description": "今天什么特别的事情都没有发生。市场波动不大。",
            "category": "economic",
            "effects": {},
        }

    def _apply_event_effects(self, event: dict):
        """Apply event effects to market prices and station state."""
        effects = event.get("effects", {})

        # Update tension level
        if "tension_level" in effects:
            tl = effects["tension_level"]
            if "set" in tl:
                self.state.global_state["tension_level"] = tl["set"]
            elif "change" in tl:
                current = self.state.global_state.get("tension_level", 50)
                self.state.global_state["tension_level"] = max(0, min(100, current + tl["change"]))

        # Update commodity prices
        tension = self.state.global_state.get("tension_level", 50)
        tension_factor = (tension - 50) / 50  # -1 to +1

        for commodity_id, info in COMMODITIES.items():
            base = info["base_price"]
            current = self.market_prices.get(commodity_id, base)

            # Event demand modifier
            modifier = 1.0
            if commodity_id in effects:
                eff = effects[commodity_id]
                if isinstance(eff, dict):
                    modifier = eff.get("demand_modifier", 1.0)

            # Tension influence
            war_sens = info.get("war_sensitivity", 0)
            peace_sens = info.get("peace_sensitivity", 0)
            if tension_factor > 0:
                tension_modifier = 1 + (tension_factor * war_sens * 0.3)
            else:
                tension_modifier = 1 + (abs(tension_factor) * peace_sens * 0.3)

            # Random market noise
            noise = 1 + random.uniform(-info["volatility"] * 0.3, info["volatility"] * 0.3)

            # Calculate new price
            new_price = current * modifier * tension_modifier * noise

            # Price bounds (30% - 500% of base)
            new_price = max(base * 0.3, min(base * 5.0, new_price))
            self.market_prices[commodity_id] = round(new_price, 2)

        # Record price history
        self.market_history.append(self.market_prices.copy())
        self.state.global_state["market_prices"] = self.market_prices.copy()

        # Handle collective challenge
        if event.get("collective_challenge"):
            self.pending_challenge = event["collective_challenge"]

    # ── Decision Processing ────────────────────────────────────────

    def _validate_decision(self, player_id: str, decision: dict) -> dict:
        """
        Validate a trader's decision.
        
        Decision format:
        {
            "actions": [
                {"type": "buy", "commodity": "military_materials", "quantity": 10},
                {"type": "sell", "commodity": "luxury_goods", "quantity": 5},
                {"type": "contribute", "commodity": "military_materials", "quantity": 3},
            ]
        }
        """
        actions = decision.get("actions", [])
        if not actions:
            return {"valid": True}  # No action is valid (hold)

        player = self.state.players.get(player_id)
        if not player:
            return {"valid": False, "error": "Player not found"}

        total_cost = 0
        total_buy_qty = 0
        sell_quantities: dict[str, int] = {}

        for action in actions:
            atype = action.get("type")
            commodity = action.get("commodity")
            quantity = action.get("quantity", 0)

            if atype not in ("buy", "sell", "contribute"):
                return {"valid": False, "error": f"Unknown action type: {atype}"}

            if commodity not in COMMODITIES:
                return {"valid": False, "error": f"Unknown commodity: {commodity}"}

            if quantity <= 0:
                return {"valid": False, "error": "Quantity must be positive"}

            if atype == "buy":
                price = self.market_prices.get(commodity, 100)
                cost = quantity * price * (1 + self.tax_rate)
                total_cost += cost
                total_buy_qty += quantity

            elif atype in ("sell", "contribute"):
                current_held = player.get("inventory", {}).get(commodity, 0)
                sold_so_far = sell_quantities.get(commodity, 0)
                if sold_so_far + quantity > current_held:
                    return {
                        "valid": False,
                        "error": f"Not enough {commodity}: have {current_held}, trying to sell/contribute {sold_so_far + quantity}",
                    }
                sell_quantities[commodity] = sold_so_far + quantity

        # Check affordability
        if total_cost > player.get("credits", 0):
            return {"valid": False, "error": f"Not enough credits: need {total_cost:.0f}, have {player.get('credits', 0):.0f}"}

        # Check warehouse capacity
        current_used = sum(player.get("inventory", {}).values())
        capacity = player.get("warehouse_capacity", 100)
        total_sell = sum(sell_quantities.values())
        if current_used + total_buy_qty - total_sell > capacity:
            return {"valid": False, "error": "Warehouse capacity exceeded"}

        return {"valid": True}

    def _resolve_decisions(self) -> dict:
        """Resolve all trading decisions for the round."""
        trades_executed = []
        contributions = {}
        price_impacts: dict[str, float] = {cid: 0 for cid in COMMODITIES}

        for player_id, decision in self.state.round_decisions.items():
            player = self.state.players.get(player_id)
            if not player:
                continue

            for action in decision.get("actions", []):
                atype = action["type"]
                commodity = action["commodity"]
                quantity = action["quantity"]
                price = self.market_prices.get(commodity, 100)

                if atype == "buy":
                    cost = quantity * price * (1 + self.tax_rate)
                    tax = quantity * price * self.tax_rate
                    player["credits"] -= cost
                    player["inventory"][commodity] = player["inventory"].get(commodity, 0) + quantity
                    self.station_fund += tax
                    price_impacts[commodity] += quantity * 0.5  # Buying increases price

                    trades_executed.append({
                        "player": player_id,
                        "type": "buy",
                        "commodity": commodity,
                        "quantity": quantity,
                        "price": price,
                        "total_cost": cost,
                    })

                elif atype == "sell":
                    revenue = quantity * price * (1 - self.tax_rate)
                    tax = quantity * price * self.tax_rate
                    player["credits"] += revenue
                    player["inventory"][commodity] = max(0, player["inventory"].get(commodity, 0) - quantity)
                    self.station_fund += tax
                    price_impacts[commodity] -= quantity * 0.5  # Selling decreases price

                    trades_executed.append({
                        "player": player_id,
                        "type": "sell",
                        "commodity": commodity,
                        "quantity": quantity,
                        "price": price,
                        "total_revenue": revenue,
                    })

                elif atype == "contribute":
                    player["inventory"][commodity] = max(0, player["inventory"].get(commodity, 0) - quantity)
                    player["contribution_to_station"] = player.get("contribution_to_station", 0) + quantity * price
                    player["reputation"] = min(100, player.get("reputation", 50) + quantity * 2)

                    contributions[commodity] = contributions.get(commodity, 0) + quantity

                    trades_executed.append({
                        "player": player_id,
                        "type": "contribute",
                        "commodity": commodity,
                        "quantity": quantity,
                    })

        # Apply supply/demand price impacts for next round
        for commodity, impact in price_impacts.items():
            if commodity in self.market_prices:
                factor = 1 + (impact * 0.01)
                self.market_prices[commodity] *= factor

        return {
            "trades": trades_executed,
            "contributions": contributions,
            "station_fund": self.station_fund,
        }

    def _update_collective_health(self, resolution: dict):
        """Update station health based on maintenance and collective challenges."""
        # Station maintenance cost
        self.station_fund -= STATION_MAINTENANCE_COST_PER_ROUND
        if self.station_fund < 0:
            # Insufficient fund → station takes damage
            self.state.collective_health -= 3
            self.station_fund = 0

        # Check collective challenge
        if self.pending_challenge:
            challenge = self.pending_challenge
            resource = challenge.get("resource", "")
            threshold = challenge.get("threshold", 0)
            contributed = resolution.get("contributions", {}).get(resource, 0)

            if contributed >= threshold:
                # Challenge passed!
                self.state.collective_health = min(100, self.state.collective_health + 5)
                challenge["result"] = "passed"
                challenge["contributed"] = contributed
            else:
                # Challenge failed
                penalty = challenge.get("failure_penalty", -10)
                self.state.collective_health += penalty  # penalty is negative
                challenge["result"] = "failed"
                challenge["contributed"] = contributed
                challenge["needed"] = threshold

            resolution["challenge_result"] = challenge
            self.pending_challenge = None

        # Tension also affects health
        tension = self.state.global_state.get("tension_level", 50)
        if tension > 80:
            self.state.collective_health -= (tension - 80) * 0.1

        self.state.collective_health = max(0, min(100, self.state.collective_health))

    def _settle_round(self, resolution: dict) -> dict:
        """Calculate end-of-round settlement."""
        # Calculate net worth for all players
        player_worths = {}
        for pid, pdata in self.state.players.items():
            inventory_value = sum(
                pdata.get("inventory", {}).get(cid, 0) * self.market_prices.get(cid, 0)
                for cid in COMMODITIES
            )
            net_worth = pdata.get("credits", 0) + inventory_value
            pdata["score"] = net_worth
            player_worths[pid] = net_worth

        return {
            "round": self.state.current_round,
            "resolution": resolution,
            "market_prices": self.market_prices.copy(),
            "tension_level": self.state.global_state.get("tension_level", 50),
            "collective_health": self.state.collective_health,
            "station_fund": self.station_fund,
            "player_net_worths": player_worths,
        }

    def _compute_final_scores(self) -> dict[str, float]:
        """Compute final scores with bonuses."""
        scores = {}
        for pid, pdata in self.state.players.items():
            inventory_value = sum(
                pdata.get("inventory", {}).get(cid, 0) * self.market_prices.get(cid, 0)
                for cid in COMMODITIES
            )
            net_worth = pdata.get("credits", 0) + inventory_value

            # Contribution bonus (10% of contribution value added to score)
            contribution_bonus = pdata.get("contribution_to_station", 0) * 0.1

            # Collective health multiplier
            health_multiplier = self.state.collective_health / 100.0

            # If station destroyed, everyone gets 0
            if self.state.collective_health <= 0:
                scores[pid] = 0
            else:
                scores[pid] = round((net_worth + contribution_bonus) * health_multiplier, 2)

        return scores

    def _get_public_state_summary(self) -> dict:
        """Public information visible to all players."""
        return {
            "round": self.state.current_round,
            "max_rounds": self.state.config.max_rounds,
            "market_prices": self.market_prices.copy(),
            "market_history": self.market_history[-5:],  # Last 5 rounds
            "tension_level": self.state.global_state.get("tension_level", 50),
            "collective_health": self.state.collective_health,
            "station_fund": round(self.station_fund, 2),
            "tax_rate": self.tax_rate,
            "player_count": len(self.state.players),
            "pending_challenge": self.pending_challenge,
        }
