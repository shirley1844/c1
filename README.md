# 长周期事件驱动多人策略游戏

一款异步多人策略游戏引擎，支持多种玩法模式。单局周期 3-7 天，事件驱动局势变化，
玩家决策影响彼此的收益，个人利益与集体生存形成博弈张力。

## 三种核心玩法模式

### 1. 星际贸易战争 (Star Trade Wars) ⭐ 首推

你是太空站上的商人，在战争与和平之间倒买倒卖。战争爆发军工原料暴涨，和平来临奢侈品升值。
但如果所有人只顾赚钱、不顾空间站防御，整个星系会覆灭——所有人一起输。

**核心博弈**: 囚徒困境 + 市场供需

### 2. 方舟号 (Exodus Ship) ⭐ 次推

你们在一艘驶向新世界的殖民飞船上。飞船有5个关键系统需要维护，资源有限。
各派系必须投票决定资源分配，同时暗中推进各自的隐藏议程。

**核心博弈**: 公地悲剧 + 投票博弈

### 3. 银河指挥官 (Galactic Command)

你指挥有限的舰队，在银河地图上部署兵力。外敌入侵需要集体防御，
但谁都想占据资源丰富的星域。去前线防守？还是后方刷资源？

**核心博弈**: 搭便车问题 + 区域控制

## 设计亮点

- **事件驱动**: 每回合的随机/AI/人工事件改变局势和收益
- **集体生存**: 个人贪婪可能导致全员失败
- **异步友好**: 每天只需 10-15 分钟决策
- **涌现叙事**: 事件+决策组合产生独特故事线
- **AI 集成**: 支持 LLM 动态生成事件

## 快速开始

```bash
# 运行全部模式演示
python examples/demo_game.py

# 只运行某个模式
python examples/demo_game.py --mode star_trade
python examples/demo_game.py --mode exodus_ship
python examples/demo_game.py --mode galactic_command

# 指定回合数和随机种子
python examples/demo_game.py --mode star_trade --rounds 12 --seed 42
```

## 项目结构

```
├── docs/
│   └── game-design.md          # 完整设计文档 (6种模式详细分析)
├── engine/
│   ├── core.py                 # 游戏引擎核心 (生命周期、状态管理)
│   ├── event_system.py         # 事件系统 (事件池、事件链、AI生成)
│   ├── player.py               # 玩家状态 (交易者、派系领袖、指挥官)
│   └── modes/
│       ├── star_trade.py       # 星际贸易战争
│       ├── exodus_ship.py      # 方舟号
│       └── galactic_command.py # 银河指挥官
├── data/
│   └── events/
│       └── star_trade_events.json  # 预置事件数据
├── examples/
│   └── demo_game.py            # 可运行演示
└── requirements.txt
```

## 技术要求

- Python 3.10+
- 无外部依赖 (核心引擎纯 Python)

## 设计文档

详见 [docs/game-design.md](docs/game-design.md)，包含:

- 6 种玩法模式的详细设计与对比
- 事件系统架构 (事件链、AI 生成)
- 博弈理论分析
- 技术架构建议
- 开发路线图
