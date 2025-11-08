# mahjong_env/utils/probability_calculator.py
"""
概率计算器
计算牌的张数概率、听牌概率等
"""

from typing import List, Dict, Tuple
import numpy as np
from .tile_utils import *


class ProbabilityCalculator:
    """概率计算器"""

    def __init__(self, total_wall: int = 136):
        self.total_wall = total_wall
        self.visible_tiles = []

    def update_visible_tiles(self, tiles: List[int]):
        """更新可见牌信息"""
        self.visible_tiles.extend(tiles)

    def calculate_tile_probability(self, tile: int, remaining_wall: int) -> float:
        """
        计算特定牌的出现概率

        Args:
            tile: 目标牌
            remaining_wall: 牌墙剩余牌数

        Returns:
            出现概率 (0-1)
        """
        if remaining_wall <= 0:
            return 0.0

        # 计算该牌剩余数量
        initial_count = 4  # 每种牌初始4张
        used_count = self.visible_tiles.count(tile)
        remaining_count = max(0, initial_count - used_count)

        return remaining_count / remaining_wall

    def calculate_win_probability(self, counts: List[int],
                                  winning_tiles: List[int],
                                  remaining_wall: int) -> float:
        """
        计算胡牌概率

        Args:
            counts: 手牌数量统计
            winning_tiles: 能胡的牌列表
            remaining_wall: 牌墙剩余牌数

        Returns:
            胡牌概率
        """
        if not winning_tiles or remaining_wall <= 0:
            return 0.0

        total_prob = 0.0

        for tile in winning_tiles:
            prob = self.calculate_tile_probability(tile, remaining_wall)
            total_prob += prob

        # 考虑自摸多轮的机会
        expected_draws = min(remaining_wall, 20)  # 估计剩余摸牌轮数
        final_prob = 1 - (1 - total_prob) ** expected_draws

        return min(1.0, final_prob)

    def estimate_remaining_tiles(self) -> List[int]:
        """
        估算各种牌的剩余数量

        Returns:
            各种牌剩余数量估计
        """
        remaining = [4] * 34  # 初始每种牌4张

        # 减去可见牌
        for tile in self.visible_tiles:
            if 0 <= tile <= 33:
                remaining[tile] = max(0, remaining[tile] - 1)

        return remaining

    def get_high_probability_tiles(self, remaining_wall: int,
                                   min_prob: float = 0.1) -> List[Tuple[int, float]]:
        """
        获取高概率出现的牌

        Args:
            remaining_wall: 牌墙剩余
            min_prob: 最小概率阈值

        Returns:
            (牌, 概率) 列表
        """
        high_prob_tiles = []
        remaining_counts = self.estimate_remaining_tiles()

        for tile in range(34):
            if remaining_counts[tile] > 0:
                prob = remaining_counts[tile] / remaining_wall
                if prob >= min_prob:
                    high_prob_tiles.append((tile, prob))

        # 按概率排序
        high_prob_tiles.sort(key=lambda x: x[1], reverse=True)
        return high_prob_tiles


def calculate_tile_probability(tile: int, visible_tiles: List[int],
                               remaining_wall: int) -> float:
    """
    快速计算单张牌概率

    Args:
        tile: 目标牌
        visible_tiles: 可见牌列表
        remaining_wall: 牌墙剩余

    Returns:
        出现概率
    """
    calculator = ProbabilityCalculator()
    calculator.update_visible_tiles(visible_tiles)
    return calculator.calculate_tile_probability(tile, remaining_wall)