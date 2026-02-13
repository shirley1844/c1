#!/usr/bin/env python3
"""
Demo: Run a full game simulation for each of the three modes.

This script demonstrates the game engine by simulating 3 AI-controlled
players making decisions across multiple rounds. It showcases:

1. Star Trade Wars — Commodity trading with collective survival
2. Exodus Ship — Colony ship resource management
3. Galactic Command — Fleet deployment and area control

Usage:
    python examples/demo_game.py
    python examples/demo_game.py --mode star_trade
    python examples/demo_game.py --mode exodus_ship
    python examples/demo_game.py --mode galactic_command
"""

import sys
import os
import json
import random
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.core import GameConfig
from engine.modes.star_trade import StarTradeEngine, COMMODITIES
from engine.modes.exodus_ship import ExodusShipEngine
from engine.modes.galactic_command import GalacticCommandEngine


# ── Utilities ──────────────────────────────────────────────────────

def separator(char="═", length=70):
    print(char * length)


def header(text, char="═"):
    separator(char)
    print(f"  {text}")
    separator(char)


def sub_header(text):
    print(f"\n{'─' * 50}")
    print(f"  {text}")
    print(f"{'─' * 50}")


def print_json(data, indent=2):
    """Pretty print a dict as formatted text (not raw JSON)."""
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, dict):
                print(f"  {k}:")
                for k2, v2 in v.items():
                    print(f"    {k2}: {v2}")
            elif isinstance(v, list):
                print(f"  {k}: [{len(v)} items]")
            else:
                print(f"  {k}: {v}")
    else:
        print(f"  {data}")


# ── AI Decision Makers ─────────────────────────────────────────────

def ai_trade_decision(player_data: dict, market_prices: dict, event: dict, round_num: int) -> dict:
    """Simple AI trader that makes semi-rational decisions."""
    actions = []
    credits = player_data.get("credits", 0)
    inventory = player_data.get("inventory", {})
    free_space = player_data.get("warehouse_capacity", 100) - sum(inventory.values())

    event_effects = event.get("effects", {})

    # Strategy: buy commodities that events boost, sell those that drop
    for commodity_id, info in COMMODITIES.items():
        effect = event_effects.get(commodity_id, {})
        demand_mod = effect.get("demand_modifier", 1.0) if isinstance(effect, dict) else 1.0
        price = market_prices.get(commodity_id, info["base_price"])
        held = inventory.get(commodity_id, 0)

        # Buy if demand is rising and we can afford it
        if demand_mod > 1.2 and free_space > 5 and credits > price * 3:
            qty = min(random.randint(2, 8), free_space, int(credits / price / 2))
            if qty > 0:
                actions.append({"type": "buy", "commodity": commodity_id, "quantity": qty})
                credits -= qty * price * 1.05
                free_space -= qty

        # Sell if demand is dropping and we hold some
        elif demand_mod < 0.8 and held > 2:
            qty = random.randint(1, max(1, held // 2))
            actions.append({"type": "sell", "commodity": commodity_id, "quantity": qty})
            free_space += qty

    # Contribute to collective challenges (sometimes)
    challenge = event.get("collective_challenge")
    if challenge and random.random() < 0.6:
        resource = challenge.get("resource", "")
        held = inventory.get(resource, 0)
        if held > 3:
            contribute = random.randint(1, max(1, held // 3))
            actions.append({"type": "contribute", "commodity": resource, "quantity": contribute})

    return {"actions": actions}


def ai_exodus_decision(player_data: dict, ship_state: dict, event: dict) -> dict:
    """Simple AI faction leader making resource allocation decisions."""
    resources = player_data.get("resources", {})
    to_ship = {}

    # Contribute some resources to the ship (30-60% of each)
    for res, amount in resources.items():
        contribution_rate = random.uniform(0.2, 0.5)
        to_ship[res] = int(amount * contribution_rate)

    decision = {
        "allocation": {
            "to_ship": to_ship,
        },
    }

    # Respond to event actions if available
    event_actions = event.get("player_actions", [])
    if event_actions:
        chosen = random.choice(event_actions)
        decision["action"] = chosen["id"]

    return decision


def ai_command_decision(player_data: dict, galaxy_state: dict, event: dict) -> dict:
    """Simple AI commander making deployment decisions."""
    available = player_data.get("fleet_reserve", 0)
    resources = player_data.get("resources", {})
    base = player_data.get("base_sector", "")

    deployments = {}
    recall = []

    # Threat-responsive deployment
    threat_dir = galaxy_state.get("threat_direction", "")
    sectors = galaxy_state.get("sectors", {})

    if available > 0:
        # Send some to threatened frontline
        if threat_dir and threat_dir in sectors:
            frontline_send = min(available, random.randint(2, 5))
            deployments[threat_dir] = frontline_send
            available -= frontline_send

        # Send some to resource sectors
        resource_sectors = [
            sid for sid, s in sectors.items()
            if s.get("type") == "resource" and sid not in galaxy_state.get("fallen_sectors", [])
        ]
        if resource_sectors and available > 0:
            target = random.choice(resource_sectors)
            resource_send = min(available, random.randint(1, 3))
            deployments[target] = resource_send
            available -= resource_send

    # Build ships if we can afford it
    build = 0
    if resources.get("minerals", 0) > 20 and resources.get("energy", 0) > 15:
        build = random.randint(0, 2)

    # Research if we have tech points
    research = None
    if resources.get("tech_points", 0) > 3 or resources.get("minerals", 0) > 15:
        research = random.choice(["weapons", "economy", "shipyard", "intelligence"])

    return {
        "deployments": deployments,
        "recall": recall,
        "build_ships": build,
        "research": research,
    }


# ── Mode Simulations ───────────────────────────────────────────────

def demo_star_trade(rounds: int = 8):
    """Run a Star Trade Wars simulation."""
    header("MODE 1: 星际贸易战争 (Star Trade Wars)")
    print("\n背景: 你是太空站上的商人。在战争与和平之间倒买倒卖,")
    print("但如果所有人只顾赚钱, 整个空间站会被摧毁。\n")

    config = GameConfig(mode="star_trade", max_rounds=rounds, min_players=3)
    engine = StarTradeEngine(config)

    # Add players
    players = {
        "alice": {"name": "Alice (激进交易者)"},
        "bob": {"name": "Bob (稳健投资者)"},
        "carol": {"name": "Carol (社区贡献者)"},
    }

    for pid, pdata in players.items():
        engine.add_player(pid, pdata)

    engine.start_game()
    print("游戏开始! 3位交易者加入了空间站。\n")

    for round_num in range(1, rounds + 1):
        sub_header(f"第 {round_num} 回合 / 共 {rounds} 回合")

        # Advance round (generates event)
        round_info = engine.advance_round()
        event = round_info.get("event", {})

        print(f"\n📡 事件: {event.get('title', '未知')}")
        print(f"   {event.get('description', '')}")

        challenge = event.get("collective_challenge")
        if challenge:
            print(f"   ⚠️  集体挑战: {challenge.get('description', '')}")
            print(f"      需要: {challenge.get('resource', '')} x{challenge.get('threshold', 0)}")

        # Each player makes a decision
        public = engine._get_public_state_summary()
        prices = public.get("market_prices", {})

        print(f"\n   市场行情:")
        for cid, price in prices.items():
            name = COMMODITIES[cid]["name"]
            base = COMMODITIES[cid]["base_price"]
            change = ((price - base) / base) * 100
            arrow = "↑" if change > 5 else ("↓" if change < -5 else "→")
            print(f"     {name}: {price:.0f} ({arrow} {change:+.0f}%)")

        print(f"   紧张度: {public.get('tension_level', 50)} | 站点生命: {public.get('collective_health', 100):.0f}%")

        for pid, pdata in engine.state.players.items():
            decision = ai_trade_decision(pdata, prices, event, round_num)
            result = engine.submit_decision(pid, decision)

            actions_str = []
            for a in decision.get("actions", []):
                if a["type"] == "buy":
                    actions_str.append(f"买入 {COMMODITIES[a['commodity']]['name']}x{a['quantity']}")
                elif a["type"] == "sell":
                    actions_str.append(f"卖出 {COMMODITIES[a['commodity']]['name']}x{a['quantity']}")
                elif a["type"] == "contribute":
                    actions_str.append(f"捐献 {COMMODITIES[a['commodity']]['name']}x{a['quantity']}")

            name = pdata.get("name", pid)
            print(f"\n   {name}:")
            print(f"     资金: {pdata.get('credits', 0):.0f} | 仓库: {sum(pdata.get('inventory', {}).values())}/{pdata.get('warehouse_capacity', 100)}")
            if actions_str:
                print(f"     操作: {', '.join(actions_str)}")
            else:
                print(f"     操作: 观望 (无操作)")

        # Resolve round
        settlement = engine.resolve_round()

        # Challenge result
        cr = settlement.get("resolution", {}).get("challenge_result")
        if cr:
            if cr.get("result") == "passed":
                print(f"\n   ✅ 集体挑战通过! 贡献了 {cr.get('contributed', 0)} 单位")
            else:
                print(f"\n   ❌ 集体挑战失败! 仅贡献 {cr.get('contributed', 0)}/{cr.get('needed', 0)}")
                print(f"      空间站受到损伤!")

        # Check game over
        if settlement.get("game_over"):
            print(f"\n   💀 {settlement.get('result')}")
            break

    # Final results
    sub_header("最终结算")
    final = engine.end_game()
    print(f"\n空间站生命值: {final.get('collective_health', 0):.0f}%")
    print(f"游戏轮次: {final.get('rounds_played', 0)}")

    scores = final.get("final_scores", {})
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    print("\n排名:")
    for i, (pid, score) in enumerate(sorted_scores, 1):
        name = engine.state.players[pid].get("name", pid)
        medal = ["🥇", "🥈", "🥉"][i - 1] if i <= 3 else "  "
        print(f"  {medal} {i}. {name}: {score:.0f} 分")

    return engine


def demo_exodus_ship(rounds: int = 8):
    """Run an Exodus Ship simulation."""
    header("MODE 2: 方舟号 (Exodus Ship)")
    print("\n背景: 地球毁灭, 最后一艘殖民飞船载着人类文明的火种驶向未知星系。")
    print("你们是飞船上不同派系的领袖, 必须合作生存, 同时追求各自的隐藏目标。\n")

    config = GameConfig(mode="exodus_ship", max_rounds=rounds, min_players=3, max_players=5)
    engine = ExodusShipEngine(config)

    # Add players with different factions
    players = {
        "eng": {"name": "Chief Engineer Zhang", "faction": "engineers"},
        "mil": {"name": "General Lee", "faction": "military"},
        "sci": {"name": "Dr. Kovacs", "faction": "science"},
    }

    for pid, pdata in players.items():
        engine.add_player(pid, pdata)

    engine.start_game()
    print("方舟号启航! 3个派系的领袖们开始了漫长的星际之旅。\n")

    for round_num in range(1, rounds + 1):
        sub_header(f"第 {round_num} 回合 / 共 {rounds} 回合 — 航程 {engine.voyage_progress:.0f}%")

        # Advance round
        round_info = engine.advance_round()
        event = round_info.get("event", {})

        print(f"\n🚀 事件: {event.get('title', '未知')}")
        print(f"   {event.get('description', '')}")

        # Show ship status
        public = engine._get_public_state_summary()
        print(f"\n   飞船系统:")
        for sid, sys_info in public.get("ship_systems", {}).items():
            health = sys_info["health"]
            bar = "█" * int(health / 10) + "░" * (10 - int(health / 10))
            status = "正常" if health > 60 else ("警告" if health > 30 else "危险!")
            print(f"     {sys_info['name']}: [{bar}] {health:.0f}% {status}")

        print(f"   危机等级: {public.get('crisis_level', 0)} | 共享资源: {public.get('shared_resources', {})}")

        # Player decisions
        for pid, pdata in engine.state.players.items():
            decision = ai_exodus_decision(pdata, public, event)
            engine.submit_decision(pid, decision)

            name = pdata.get("name", pid)
            faction = pdata.get("faction_name", "")
            to_ship = decision.get("allocation", {}).get("to_ship", {})
            contrib_str = ", ".join(f"{r}: {a}" for r, a in to_ship.items() if a > 0)

            print(f"\n   {name} [{faction}]:")
            print(f"     人口: {pdata.get('population', 0)} | 士气: {pdata.get('morale', 0):.0f}")
            print(f"     贡献给飞船: {contrib_str or '无'}")
            if decision.get("action"):
                print(f"     事件响应: {decision['action']}")

        # Resolve
        settlement = engine.resolve_round()
        maintenance = settlement.get("resolution", {}).get("maintenance", {})

        print(f"\n   维护报告: ", end="")
        statuses = []
        for sid, status in maintenance.items():
            name = SHIP_SYSTEMS_NAMES.get(sid, sid)
            emoji = "✅" if status == "maintained" else "⚠️"
            statuses.append(f"{emoji}{name}")
        print(", ".join(statuses))

        print(f"   航程进度: {engine.voyage_progress:.0f}% | 平均系统健康: {engine.state.collective_health:.0f}%")

        if engine.voyage_progress >= engine.total_voyage:
            print("\n   🎉 方舟号成功抵达目的地!")
            break

        if engine.state.collective_health <= 0:
            print("\n   💀 飞船系统全面崩溃... 方舟号迷失在星际空间中。")
            break

    # Final results
    sub_header("最终结算")
    final = engine.end_game()
    arrived = engine.voyage_progress >= engine.total_voyage
    print(f"\n方舟号{'成功抵达!' if arrived else '未能到达目的地...'}")
    print(f"航程完成: {engine.voyage_progress:.0f}%")
    print(f"飞船健康: {final.get('collective_health', 0):.0f}%")

    scores = final.get("final_scores", {})
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    print("\n派系排名:")
    for i, (pid, score) in enumerate(sorted_scores, 1):
        pdata = engine.state.players[pid]
        name = pdata.get("name", pid)
        faction = pdata.get("faction_name", "")
        medal = ["🥇", "🥈", "🥉"][i - 1] if i <= 3 else "  "
        print(f"  {medal} {i}. {name} [{faction}]: {score:.0f} 分")

    return engine


# Lookup for maintenance display
SHIP_SYSTEMS_NAMES = {
    "engine": "引擎",
    "shield": "护盾",
    "ecology": "生态舱",
    "comms": "通讯",
    "medbay": "医疗舱",
}


def demo_galactic_command(rounds: int = 8):
    """Run a Galactic Command simulation."""
    header("MODE 3: 银河指挥官 (Galactic Command)")
    print("\n背景: 银河联邦面临外部入侵。你是星区指挥官,")
    print("需要在防御共同威胁和争夺资源之间做出抉择。\n")

    config = GameConfig(mode="galactic_command", max_rounds=rounds, min_players=3, max_players=6)
    engine = GalacticCommandEngine(config)

    players = {
        "hawk": {"name": "Admiral Hawk (鹰派)"},
        "fox": {"name": "Commander Fox (狐派)"},
        "bear": {"name": "General Bear (熊派)"},
    }

    for pid, pdata in players.items():
        engine.add_player(pid, pdata)

    engine.start_game()
    print("银河战争开始! 3位指挥官接管各自的星区。\n")

    for round_num in range(1, rounds + 1):
        sub_header(f"第 {round_num} 回合 / 共 {rounds} 回合")

        round_info = engine.advance_round()
        event = round_info.get("event", {})

        print(f"\n⚔️  事件: {event.get('title', '未知')}")
        print(f"   {event.get('description', '')}")

        public = engine._get_public_state_summary()
        threat = public.get("threat_level", 0)
        threat_dir = public.get("threat_direction", "未知")

        print(f"\n   威胁等级: {'█' * int(threat / 10)}{'░' * (10 - int(threat / 10))} {threat:.0f}")
        print(f"   威胁方向: {threat_dir}")
        print(f"   联邦健康: {public.get('collective_health', 100):.0f}%")
        print(f"   陷落星域: {public.get('fallen_sectors', []) or '无'}")

        # Show key sectors
        sectors = public.get("sectors", {})
        frontline_sectors = {k: v for k, v in sectors.items() if v.get("type") == "frontline"}
        if frontline_sectors:
            print(f"\n   前线状态:")
            for sid, sinfo in frontline_sectors.items():
                ships = sinfo.get("total_ships", 0)
                thr = sinfo.get("threat", 0)
                status = "安全" if ships > thr else ("危险" if thr > 0 else "平静")
                print(f"     {sinfo['name']}: 驻军{ships}艘 | 威胁{thr:.0f} | {status}")

        # Player decisions
        for pid, pdata in engine.state.players.items():
            decision = ai_command_decision(pdata, public, event)
            engine.submit_decision(pid, decision)

            name = pdata.get("name", pid)
            fleet = pdata.get("fleet_total", 0)
            reserve = pdata.get("fleet_reserve", 0)

            print(f"\n   {name}:")
            print(f"     舰队: {fleet}艘 (预备: {reserve})")
            print(f"     资源: {pdata.get('resources', {})}")
            deps = decision.get("deployments", {})
            if deps:
                dep_str = ", ".join(f"{s}: {c}艘" for s, c in deps.items())
                print(f"     部署: {dep_str}")
            if decision.get("build_ships"):
                print(f"     建造: {decision['build_ships']}艘新舰")
            if decision.get("research"):
                print(f"     研究: {decision['research']}")

        # Resolve
        settlement = engine.resolve_round()
        combat = settlement.get("resolution", {}).get("combat", {})
        if combat:
            print(f"\n   战斗报告:")
            for sector_id, result in combat.items():
                sector_name = engine.sectors.get(sector_id, {}).get("name", sector_id)
                if result.get("result") == "defended":
                    print(f"     ✅ {sector_name}: 防御成功 (防御力{result['defense']:.0f} vs 威胁{result['threat']:.0f})")
                else:
                    print(f"     ❌ {sector_name}: 防线突破! (防御力{result['defense']:.0f} vs 威胁{result['threat']:.0f})")

        if engine.state.collective_health <= 0:
            print("\n   💀 银河联邦沦陷... 文明之光熄灭。")
            break

    # Final results
    sub_header("最终结算")
    final = engine.end_game()
    print(f"\n联邦状态: {'存活' if final.get('collective_health', 0) > 0 else '毁灭'}")
    print(f"联邦健康: {final.get('collective_health', 0):.0f}%")
    print(f"陷落星域: {engine.fallen_sectors or '无'}")

    scores = final.get("final_scores", {})
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    print("\n指挥官排名:")
    for i, (pid, score) in enumerate(sorted_scores, 1):
        name = engine.state.players[pid].get("name", pid)
        defense = engine.state.players[pid].get("defense_contribution", 0)
        medal = ["🥇", "🥈", "🥉"][i - 1] if i <= 3 else "  "
        print(f"  {medal} {i}. {name}: {score:.0f} 分 (防御贡献: {defense:.0f})")

    return engine


# ── Main ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Run game mode demos",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Modes:
  star_trade       星际贸易战争 - Commodity trading with collective survival
  exodus_ship      方舟号 - Colony ship resource management
  galactic_command 银河指挥官 - Fleet deployment and area control
  all              Run all three demos (default)
        """,
    )
    parser.add_argument(
        "--mode", "-m",
        choices=["star_trade", "exodus_ship", "galactic_command", "all"],
        default="all",
        help="Which game mode to demo",
    )
    parser.add_argument(
        "--rounds", "-r",
        type=int, default=8,
        help="Number of rounds to simulate (default: 8)",
    )
    parser.add_argument(
        "--seed", "-s",
        type=int, default=None,
        help="Random seed for reproducible results",
    )

    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    print()
    header("长周期事件驱动多人策略游戏 — 原型演示", "╔═╗")
    print("  三种玩法模式的AI模拟演示")
    print("  每种模式展示: 事件驱动 + 玩家博弈 + 集体生存\n")

    if args.mode in ("star_trade", "all"):
        demo_star_trade(args.rounds)
        print("\n")

    if args.mode in ("exodus_ship", "all"):
        demo_exodus_ship(args.rounds)
        print("\n")

    if args.mode in ("galactic_command", "all"):
        demo_galactic_command(args.rounds)
        print("\n")

    header("演示结束")
    print("\n详细设计文档: docs/game-design.md")
    print("源代码: engine/ 目录\n")


if __name__ == "__main__":
    main()
