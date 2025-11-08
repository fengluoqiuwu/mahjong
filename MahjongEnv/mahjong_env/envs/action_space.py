# mahjong_env/envs/action_space.py
"""
动作空间定义
将麻将动作映射为离散动作空间
"""

import numpy as np
from typing import List, Tuple, Dict
from enum import IntEnum


class ActionType(IntEnum):
    """动作类型枚举"""
    DISCARD = 0  # 出牌
    PONG = 1  # 碰
    CHOW = 2  # 吃
    KONG = 3  # 杠
    WIN = 4  # 胡
    PASS = 5  # 过


class MahjongActionSpace:
    """麻将动作空间"""

    def __init__(self):
        # 动作空间维度
        self.action_dim = 34 + 34 + (27 * 3) + 34 + 1 + 1  # 出牌 + 碰 + 吃 + 杠 + 胡 + 过

        # 动作映射
        self._action_map = self._build_action_map()
        self._reverse_action_map = {v: k for k, v in self._action_map.items()}

    def _build_action_map(self) -> Dict[Tuple, int]:
        """构建动作映射表"""
        action_map = {}
        action_idx = 0

        # 出牌动作 (34种)
        for tile in range(34):
            action_map[(ActionType.DISCARD, tile)] = action_idx
            action_idx += 1

        # 碰牌动作 (34种)
        for tile in range(34):
            action_map[(ActionType.PONG, tile)] = action_idx
            action_idx += 1

        # 吃牌动作 (27种起始牌 * 3种吃法)
        for start_tile in range(27):
            if start_tile % 9 <= 6:  # 可以组成顺子
                for chow_type in range(3):  # 左吃/中吃/右吃
                    action_map[(ActionType.CHOW, start_tile, chow_type)] = action_idx
                    action_idx += 1

        # 杠牌动作 (34种)
        for tile in range(34):
            action_map[(ActionType.KONG, tile)] = action_idx
            action_idx += 1

        # 胡牌动作 (1种)
        action_map[(ActionType.WIN,)] = action_idx
        action_idx += 1

        # 过牌动作 (1种)
        action_map[(ActionType.PASS,)] = action_idx

        return action_map

    def action_to_index(self, action: Tuple) -> int:
        """将动作转换为索引"""
        return self._action_map.get(action, -1)

    def index_to_action(self, index: int) -> Tuple:
        """将索引转换为动作"""
        return self._reverse_action_map.get(index, (ActionType.PASS,))

    def get_valid_actions(self, state_ptr: int, player_id: int) -> np.ndarray:
        """
        获取有效动作掩码

        Args:
            state_ptr: C状态指针
            player_id: 玩家ID

        Returns:
            有效动作掩码 (action_dim,)
        """
        valid_actions = np.zeros(self.action_dim, dtype=np.bool_)

        # 从C状态获取有效动作
        # 这里需要调用C层函数来获取有效动作

        return valid_actions

    @property
    def shape(self) -> Tuple[int]:
        """返回动作空间形状"""
        return (self.action_dim,)