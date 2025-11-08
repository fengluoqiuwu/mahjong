# mahjong_env/utils/tile_utils.py
"""
麻将牌工具函数
高效处理牌值转换、分类和排序
"""

from typing import List, Dict, Tuple, Set
import numpy as np

# 牌型常量
SUIT_CHARACTERS = 0  # 万: 0-8
SUIT_BAMBOO = 1  # 条: 9-17
SUIT_DOT = 2  # 筒: 18-26
SUIT_HONORS = 3  # 字牌: 27-33

# 花色名称
SUIT_NAMES = {
    SUIT_CHARACTERS: "万",
    SUIT_BAMBOO: "条",
    SUIT_DOT: "筒",
    SUIT_HONORS: "字"
}

# 字牌名称
HONOR_NAMES = {
    27: "东", 28: "南", 29: "西", 30: "北",
    31: "中", 32: "发", 33: "白"
}


def tile_to_string(tile: int) -> str:
    """
    将牌值转换为可读字符串

    Args:
        tile: 牌值 (0-33)

    Returns:
        牌的可读字符串表示
    """
    if not 0 <= tile <= 33:
        return "无效牌"

    if tile <= 26:
        # 数牌
        suit = tile // 9
        rank = tile % 9 + 1
        suit_names = ["万", "条", "筒"]
        return f"{rank}{suit_names[suit]}"
    else:
        # 字牌
        return HONOR_NAMES.get(tile, "无效牌")


def string_to_tile(tile_str: str) -> int:
    """
    将字符串转换为牌值

    Args:
        tile_str: 牌字符串，如 "1万", "东", "中"

    Returns:
        牌值 (0-33)，无效返回 -1
    """
    if not tile_str:
        return -1

    # 字牌处理
    honor_mapping = {v: k for k, v in HONOR_NAMES.items()}
    if tile_str in honor_mapping:
        return honor_mapping[tile_str]

    # 数牌处理
    if len(tile_str) < 2:
        return -1

    rank_char = tile_str[0]
    suit_char = tile_str[1]

    if not rank_char.isdigit():
        return -1

    rank = int(rank_char)
    if not 1 <= rank <= 9:
        return -1

    suit_mapping = {"万": 0, "条": 1, "筒": 2}
    if suit_char not in suit_mapping:
        return -1

    suit = suit_mapping[suit_char]
    return suit * 9 + (rank - 1)


def get_tile_suit(tile: int) -> int:
    """
    获取牌的花色

    Args:
        tile: 牌值 (0-33)

    Returns:
        花色: 0=万, 1=条, 2=筒, 3=字
    """
    if not 0 <= tile <= 33:
        return -1

    if tile <= 26:
        return tile // 9
    else:
        return SUIT_HONORS


def get_tile_rank(tile: int) -> int:
    """
    获取牌的数值（字牌返回-1）

    Args:
        tile: 牌值 (0-33)

    Returns:
        数值 (1-9)，字牌返回-1
    """
    if not 0 <= tile <= 26:
        return -1
    return (tile % 9) + 1


def is_suit_tile(tile: int) -> bool:
    """判断是否为数牌"""
    return 0 <= tile <= 26


def is_honor_tile(tile: int) -> bool:
    """判断是否为字牌"""
    return 27 <= tile <= 33


def is_wind_tile(tile: int) -> bool:
    """判断是否为风牌"""
    return 27 <= tile <= 30


def is_dragon_tile(tile: int) -> bool:
    """判断是否为箭牌"""
    return 31 <= tile <= 33


def sort_hand(hand: List[int]) -> List[int]:
    """
    对手牌进行排序（万->条->筒->字，从小到大）

    Args:
        hand: 手牌列表

    Returns:
        排序后的手牌
    """
    return sorted(hand, key=lambda x: (get_tile_suit(x), get_tile_rank(x) if is_suit_tile(x) else x))


def count_tiles(hand: List[int]) -> List[int]:
    """
    统计手牌中每种牌的数量

    Args:
        hand: 手牌列表

    Returns:
        长度为34的列表，每个元素表示对应牌的数量
    """
    counts = [0] * 34
    for tile in hand:
        if 0 <= tile <= 33:
            counts[tile] += 1
    return counts


def find_duplicates(counts: List[int], min_count: int = 2) -> List[int]:
    """
    查找重复牌（对子、刻子等）

    Args:
        counts: 牌数量统计
        min_count: 最小重复次数

    Returns:
        重复的牌列表
    """
    duplicates = []
    for tile in range(34):
        if counts[tile] >= min_count:
            duplicates.append(tile)
    return duplicates


def hand_to_string(hand: List[int]) -> str:
    """将手牌转换为可读字符串"""
    return " ".join(tile_to_string(tile) for tile in sort_hand(hand))


def counts_to_hand(counts: List[int]) -> List[int]:
    """将数量统计转换为手牌列表"""
    hand = []
    for tile in range(34):
        hand.extend([tile] * counts[tile])
    return hand