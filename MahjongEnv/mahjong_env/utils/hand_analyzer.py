# mahjong_env/utils/hand_analyzer.py
"""
手牌分析器
分析手牌结构、潜在组合和得分潜力
"""

from typing import List, Dict, Tuple, Set, Any
import numpy as np
from .tile_utils import *


class HandAnalyzer:
    """手牌分析器"""

    def __init__(self, counts: List[int]):
        """
        初始化分析器

        Args:
            counts: 手牌数量统计（长度34）
        """
        self.counts = counts.copy()
        self.total_tiles = sum(counts)

    def find_isolated_tiles(self, threshold: int = 1) -> List[int]:
        """
        查找孤张牌（周围没有相关牌的牌）

        Args:
            threshold: 孤立阈值

        Returns:
            孤张牌列表
        """
        isolated = []

        for tile in range(34):
            if self.counts[tile] == 0:
                continue

            if is_honor_tile(tile):
                # 字牌只检查自身
                if self.counts[tile] <= threshold:
                    isolated.append(tile)
            else:
                # 数牌检查相邻牌
                suit = get_tile_suit(tile)
                rank = get_tile_rank(tile)

                # 检查相邻牌的存在情况
                adjacent_count = 0
                for offset in [-2, -1, 1, 2]:
                    adj_rank = rank + offset
                    if 1 <= adj_rank <= 9:
                        adj_tile = suit * 9 + (adj_rank - 1)
                        if self.counts[adj_tile] > 0:
                            adjacent_count += 1

                if adjacent_count <= threshold:
                    isolated.append(tile)

        return isolated

    def find_potential_chows(self) -> List[Tuple[int, int, int]]:
        """
        查找潜在的吃牌组合

        Returns:
            可能的顺子列表 (start_tile, middle_tile, end_tile)
        """
        potential_chows = []

        # 只检查数牌
        for suit in range(3):  # 万、条、筒
            for start_rank in range(1, 8):  # 顺子起始 rank 1-7
                tiles = [
                    suit * 9 + (start_rank - 1),
                    suit * 9 + start_rank,
                    suit * 9 + (start_rank + 1)
                ]

                # 检查是否可能形成顺子（至少有两张相关牌）
                related_count = 0
                for t in tiles:
                    if self.counts[t] > 0:
                        related_count += 1

                if related_count >= 2:
                    potential_chows.append(tuple(tiles))

        return potential_chows

    def find_potential_pungs(self) -> List[int]:
        """
        查找潜在的碰牌组合

        Returns:
            可能形成刻子的牌列表
        """
        potential_pungs = []

        for tile in range(34):
            if self.counts[tile] >= 2:  # 至少有2张，可以碰
                potential_pungs.append(tile)

        return potential_pungs

    def calculate_hand_value(self) -> Dict[str, Any]:
        """
        计算手牌价值评估

        Returns:
            手牌价值字典
        """
        value_info = {
            'total_tiles': self.total_tiles,
            'pairs_count': 0,
            'pungs_potential': 0,
            'chows_potential': 0,
            'isolated_tiles': 0,
            'honors_count': 0
        }

        # 统计对子
        for tile in range(34):
            if self.counts[tile] >= 2:
                value_info['pairs_count'] += 1

        # 统计字牌
        for tile in range(27, 34):
            value_info['honors_count'] += self.counts[tile]

        # 统计刻子潜力
        value_info['pungs_potential'] = len(self.find_potential_pungs())

        # 统计顺子潜力
        value_info['chows_potential'] = len(self.find_potential_chows())

        # 统计孤张
        value_info['isolated_tiles'] = len(self.find_isolated_tiles())

        return value_info

    def get_discard_candidates(self) -> List[int]:
        """
        获取建议弃牌候选

        Returns:
            建议弃牌的牌列表（按优先级排序）
        """
        # 分析手牌价值
        value_info = self.calculate_hand_value()

        discard_candidates = []

        # 1. 孤张字牌优先
        isolated_honors = [t for t in self.find_isolated_tiles() if is_honor_tile(t)]
        discard_candidates.extend(isolated_honors)

        # 2. 孤张数牌
        isolated_suits = [t for t in self.find_isolated_tiles() if is_suit_tile(t)]
        discard_candidates.extend(isolated_suits)

        # 3. 多余的对子（超过2个对子时）
        pairs = [t for t in range(34) if self.counts[t] >= 2]
        if len(pairs) > 2:
            # 保留价值较高的对子，弃掉价值较低的
            pair_values = []
            for pair in pairs:
                value = 0
                if is_honor_tile(pair):
                    value += 2  # 字牌对子价值较高
                if self.counts[pair] >= 3:
                    value += 1  # 接近刻子
                pair_values.append((value, pair))

            # 按价值排序，价值低的优先弃
            pair_values.sort()
            discard_candidates.extend([p for _, p in pair_values[:len(pairs) - 2]])

        return discard_candidates


def analyze_hand_structure(counts: List[int]) -> Dict[str, Any]:
    """
    快速分析手牌结构

    Args:
        counts: 手牌数量统计

    Returns:
        手牌结构分析结果
    """
    analyzer = HandAnalyzer(counts)
    return analyzer.calculate_hand_value()


def find_potential_melds(counts: List[int]) -> Dict[str, List]:
    """
    查找所有可能的副露组合

    Args:
        counts: 手牌数量统计

    Returns:
        各种副露可能性字典
    """
    analyzer = HandAnalyzer(counts)

    return {
        'chows': analyzer.find_potential_chows(),
        'pungs': analyzer.find_potential_pungs(),
        'isolated': analyzer.find_isolated_tiles()
    }


def calculate_hand_score_potential(counts: List[int], melds: List[List[int]] = None) -> float:
    """
    计算手牌得分潜力

    Args:
        counts: 手牌数量统计
        melds: 已有副露

    Returns:
        得分潜力值（0-1）
    """
    if melds is None:
        melds = []

    analyzer = HandAnalyzer(counts)
    value_info = analyzer.calculate_hand_value()

    # 基础潜力计算
    potential = 0.0

    # 对子数量影响
    pair_factor = min(value_info['pairs_count'] / 3.0, 1.0)
    potential += pair_factor * 0.3

    # 刻子潜力
    pung_factor = min(value_info['pungs_potential'] / 5.0, 1.0)
    potential += pung_factor * 0.3

    # 顺子潜力
    chow_factor = min(value_info['chows_potential'] / 4.0, 1.0)
    potential += chow_factor * 0.2

    # 孤张影响（负向）
    isolated_factor = min(value_info['isolated_tiles'] / 8.0, 1.0)
    potential -= isolated_factor * 0.2

    # 已有副露加成
    meld_bonus = len(melds) * 0.1
    potential += min(meld_bonus, 0.2)

    return max(0.0, min(1.0, potential))