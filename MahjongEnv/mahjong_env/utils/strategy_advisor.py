# mahjong_env/utils/strategy_advisor.py
"""
策略建议器
提供出牌建议、动作选择等策略支持
"""

from typing import List, Dict, Tuple, Any
from .tile_utils import *
from .hand_analyzer import *


class StrategyAdvisor:
    """策略建议器"""

    def __init__(self):
        self.hand_analyzer = None

    def get_discard_advice(self, counts: List[int],
                           visible_tiles: List[int] = None,
                           game_phase: str = "early") -> List[Tuple[int, float]]:
        """
        获取出牌建议

        Args:
            counts: 手牌数量统计
            visible_tiles: 可见牌列表（已打出的牌）
            game_phase: 游戏阶段 "early"/"middle"/"late"

        Returns:
            (牌, 评分) 列表，评分越低越建议打出
        """
        self.hand_analyzer = HandAnalyzer(counts)

        if visible_tiles is None:
            visible_tiles = []

        # 计算每种牌的弃牌评分
        discard_scores = []

        for tile in range(34):
            if counts[tile] == 0:
                continue

            score = self._calculate_discard_score(tile, counts, visible_tiles, game_phase)
            discard_scores.append((tile, score))

        # 按评分排序（评分低的优先弃）
        discard_scores.sort(key=lambda x: x[1])
        return discard_scores

    def _calculate_discard_score(self, tile: int, counts: List[int],
                                 visible_tiles: List[int], game_phase: str) -> float:
        """计算弃牌评分"""
        score = 0.0

        # 基础价值
        base_value = self._get_tile_base_value(tile)
        score += base_value

        # 孤立程度
        if tile in self.hand_analyzer.find_isolated_tiles():
            score -= 2.0  # 孤张优先弃

        # 重复数量
        if counts[tile] == 1:
            score -= 1.0  # 单张优先弃
        elif counts[tile] >= 2:
            score += 1.0  # 对子/刻子保留

        # 游戏阶段调整
        if game_phase == "late":
            # 后期保留安全牌
            if self._is_safe_tile(tile, visible_tiles):
                score += 1.0
        elif game_phase == "early":
            # 早期弃掉孤张字牌
            if is_honor_tile(tile) and counts[tile] == 1:
                score -= 1.0

        # 向听数影响
        temp_counts = counts.copy()
        temp_counts[tile] -= 1

        return score

    def _get_tile_base_value(self, tile: int) -> float:
        """获取牌的基础价值"""
        if is_honor_tile(tile):
            return 1.0  # 字牌基础价值较高
        else:
            rank = get_tile_rank(tile)
            # 中张牌价值较高，边张价值较低
            if 4 <= rank <= 6:
                return 0.8
            elif 2 <= rank <= 8:
                return 0.5
            else:
                return 0.2  # 1、9边张

    def _is_safe_tile(self, tile: int, visible_tiles: List[int]) -> bool:
        """判断是否为安全牌"""
        # 简化实现：如果该牌已经出现3张，则相对安全
        visible_count = visible_tiles.count(tile)
        return visible_count >= 3

    def get_action_priority(self, counts: List[int],
                            last_discard: int = -1,
                            can_win: bool = False) -> List[Tuple[str, float]]:
        """
        获取动作优先级

        Args:
            counts: 手牌数量统计
            last_discard: 最后打出的牌
            can_win: 是否可以胡牌

        Returns:
            (动作, 优先级) 列表，优先级高的优先执行
        """
        actions = []

        # 胡牌最高优先级
        if can_win:
            actions.append(("win", 100.0))

        # 杠牌
        for tile in range(34):
            if counts[tile] == 4:  # 暗杠
                actions.append(("kong", 90.0))
                break
            elif counts[tile] == 3 and last_discard == tile:  # 明杠
                actions.append(("kong", 85.0))
                break

        # 碰牌
        if last_discard >= 0 and counts[last_discard] >= 2:
            actions.append(("pong", 80.0))

        # 吃牌（简化：如果有顺子可能则吃）
        if last_discard >= 0 and is_suit_tile(last_discard):
            suit = get_tile_suit(last_discard)
            rank = get_tile_rank(last_discard)

            # 检查可能的顺子组合
            for offset in [-2, -1, 0]:
                start_rank = rank + offset
                if 1 <= start_rank <= 7:
                    tiles = [suit * 9 + (start_rank + i - 1) for i in range(3)]
                    if last_discard in tiles:
                        # 检查手牌是否包含其他两张
                        other_tiles = [t for t in tiles if t != last_discard]
                        if all(counts[t] > 0 for t in other_tiles):
                            actions.append(("chow", 70.0))
                            break

        # 摸牌（默认动作）
        actions.append(("draw", 10.0))

        return actions


def get_discard_suggestion(counts: List[int],
                           visible_tiles: List[int] = None,
                           game_phase: str = "middle") -> List[int]:
    """
    获取出牌建议

    Args:
        counts: 手牌数量统计
        visible_tiles: 可见牌列表
        game_phase: 游戏阶段

    Returns:
        建议弃牌的牌列表（按优先级排序）
    """
    advisor = StrategyAdvisor()
    suggestions = advisor.get_discard_advice(counts, visible_tiles, game_phase)
    return [tile for tile, score in suggestions]