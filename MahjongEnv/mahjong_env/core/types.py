# mahjong_env/core/types.py
"""
类型与数据结构定义（Python 侧）
---------------------------------
本文件提供麻将游戏的常量、动作枚举、数据结构和快照类型。
旨在为 Python 层提供：
1. 清晰的动作/状态定义
2. 对外导出快照、日志记录
3. 便于与 C 内核交互
"""

from dataclasses import dataclass
from typing import List

# -------------------- 基本常量 --------------------

TILE_TYPES = 34      # 0..33 共34种牌：
                     #   - 筒条万各9种牌 x3（0..26）
                     #   - 风牌 东南西北（27..30）
                     #   - 箭牌 中发白（31..33）
COPIES = 4           # 每种牌4张
TOTAL_TILES = TILE_TYPES * COPIES  # 136 张标准麻将牌总数
PLAYERS = 4          # 玩家人数

# -------------------- 动作类型枚举 --------------------

# 玩家可能的操作类型：
ACTION_DRAW = 0       # 摸牌（从牌墙取一张牌）
ACTION_DISCARD = 1    # 出牌（打出手中一张牌）
ACTION_PONG = 2       # 碰牌（三张相同牌，需前一玩家打出）
ACTION_CHOW = 3       # 吃牌（顺子，只有下家可吃）
ACTION_KONG = 4       # 杠牌（暗杠/明杠/加杠）
ACTION_WIN = 5        # 胡牌（自摸或放炮）
ACTION_PASS = 6       # 过牌（放弃可操作机会）

# -------------------- Meld（副露）类型 --------------------

MELD_CHOW = 0         # 吃
MELD_PONG = 1         # 碰
MELD_KONG = 2         # 杠

# -------------------- 数据结构 --------------------

@dataclass
class Action:
    """
    玩家动作结构
    ----------------
    type: 动作类型（ACTION_*）
    tile: 牌值（0..33）
    from_player: 当动作为碰/吃/杠时，牌的来源玩家编号
    """
    type: int
    tile: int
    from_player: int = -1

@dataclass
class MeldView:
    """
    副露视图（用于外部查看玩家副露牌）
    -----------------------------
    type: 副露类型（MELD_*）
    tiles: 副露牌列表（顺序通常从小到大）
    from_player: 出牌来源玩家（碰/杠的来源玩家，吃牌为下家）
    """
    type: int
    tiles: List[int]
    from_player: int

@dataclass
class StateSnapshot:
    """
    游戏快照
    -----------------------------
    提供 Python 层可读的完整状态快照，用于：
    - 游戏回放
    - 日志记录
    - AI 状态输入

    属性说明：
    - current_player: 当前行动玩家编号（0..3）
    - dealer: 庄家玩家编号
    - wall_remaining: 牌墙剩余牌数
    - hands: 每位玩家手牌计数，形状 [PLAYERS][TILE_TYPES]，每个元素表示该牌张数
    - discards: 每位玩家弃牌序列
    - melds: 每位玩家副露牌列表，每个副露为 MeldView 对象
    - last_discard_tile: 最近弃牌的牌值
    - last_discard_player: 最近弃牌的玩家编号
    """
    current_player: int
    dealer: int
    wall_remaining: int
    hands: List[List[int]]       # PLAYERS x TILE_TYPES counts
    discards: List[List[int]]    # PLAYERS x 弃牌序列
    melds: List[List[MeldView]]  # PLAYERS x 副露列表
    last_discard_tile: int
    last_discard_player: int
