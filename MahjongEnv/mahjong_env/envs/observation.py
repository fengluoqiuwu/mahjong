# mahjong_env/envs/observation.py
"""
观察空间处理器
将C层内存直接映射为numpy数组，避免拷贝
"""

import numpy as np
from typing import Dict, List, Any
import ctypes


class ObservationProcessor:
    """观察空间处理器 - 零拷贝内存映射"""

    def __init__(self):
        # 观察空间维度定义
        self.observation_shape = {
            'hand': (34,),  # 手牌 one-hot
            'melds': (4, 4, 38),  # 副露信息 [玩家, 副露位置, 特征]
            'discards': (4, 136, 2),  # 弃牌信息 [玩家, 弃牌位置, 特征]
            'wall': (136,),  # 牌墙剩余
            'game_state': (20,),  # 游戏状态
            'player_info': (4, 8)  # 玩家信息
        }

    def state_to_observation(self, state_ptr: int, player_id: int) -> Dict[str, np.ndarray]:
        """
        将C状态指针转换为观察空间

        Args:
            state_ptr: C GameState 结构体指针
            player_id: 当前玩家ID

        Returns:
            观察空间字典
        """
        # 直接从C内存创建numpy数组视图（零拷贝）
        obs = {}

        # 获取手牌观察
        obs['hand'] = self._get_hand_observation(state_ptr, player_id)

        # 获取副露观察
        obs['melds'] = self._get_melds_observation(state_ptr)

        # 获取弃牌观察
        obs['discards'] = self._get_discards_observation(state_ptr)

        # 获取游戏状态观察
        obs['game_state'] = self._get_game_state_observation(state_ptr, player_id)

        # 获取玩家信息
        obs['player_info'] = self._get_player_info_observation(state_ptr)

        return obs

    def _get_hand_observation(self, state_ptr: int, player_id: int) -> np.ndarray:
        """获取手牌观察 - 直接从C数组映射"""
        # 从C结构体直接访问手牌数组
        hand_ptr = state_ptr + self._get_hand_offset(player_id)

        # 创建numpy数组视图（零拷贝）
        hand_array = np.ctypeslib.as_array(
            ctypes.cast(hand_ptr, ctypes.POINTER(ctypes.c_uint8)),
            (34,)
        )

        return hand_array.astype(np.float32)

    def _get_melds_observation(self, state_ptr: int) -> np.ndarray:
        """获取副露观察"""
        melds_obs = np.zeros((4, 4, 38), dtype=np.float32)

        # 从C结构体读取副露信息
        for player in range(4):
            meld_count_ptr = state_ptr + self._get_meld_count_offset(player)
            meld_count = ctypes.cast(meld_count_ptr, ctypes.POINTER(ctypes.c_int))[0]

            for i in range(min(meld_count, 4)):
                meld_ptr = state_ptr + self._get_meld_offset(player, i)
                self._encode_meld(meld_ptr, melds_obs[player, i])

        return melds_obs

    def _get_discards_observation(self, state_ptr: int) -> np.ndarray:
        """获取弃牌观察"""
        discards_obs = np.zeros((4, 136, 2), dtype=np.float32)

        for player in range(4):
            discard_count_ptr = state_ptr + self._get_discard_count_offset(player)
            discard_count = ctypes.cast(discard_count_ptr, ctypes.POINTER(ctypes.c_int))[0]

            for i in range(min(discard_count, 136)):
                tile_ptr = state_ptr + self._get_discard_tile_offset(player, i)
                tile = ctypes.cast(tile_ptr, ctypes.POINTER(ctypes.c_uint8))[0]

                # 编码弃牌信息 [牌值, 顺序]
                discards_obs[player, i, 0] = tile
                discards_obs[player, i, 1] = i / 136.0  # 归一化顺序

        return discards_obs

    def _get_game_state_observation(self, state_ptr: int, player_id: int) -> np.ndarray:
        """获取游戏状态观察"""
        state_obs = np.zeros(20, dtype=np.float32)

        # 当前玩家
        current_player_ptr = state_ptr + self._get_current_player_offset()
        current_player = ctypes.cast(current_player_ptr, ctypes.POINTER(ctypes.c_int))[0]
        state_obs[0] = 1.0 if current_player == player_id else 0.0

        # 庄家
        dealer_ptr = state_ptr + self._get_dealer_offset()
        dealer = ctypes.cast(dealer_ptr, ctypes.POINTER(ctypes.c_int))[0]
        state_obs[1] = 1.0 if dealer == player_id else 0.0

        # 牌墙剩余
        wall_index_ptr = state_ptr + self._get_wall_index_offset()
        wall_index = ctypes.cast(wall_index_ptr, ctypes.POINTER(ctypes.c_int))[0]
        state_obs[2] = (136 - wall_index) / 136.0  # 归一化

        # 最后弃牌
        last_discard_ptr = state_ptr + self._get_last_discard_offset()
        last_discard = ctypes.cast(last_discard_ptr, ctypes.POINTER(ctypes.c_int))[0]
        state_obs[3] = last_discard / 33.0 if last_discard >= 0 else 0.0

        return state_obs

    def _get_player_info_observation(self, state_ptr: int) -> np.ndarray:
        """获取玩家信息观察"""
        player_obs = np.zeros((4, 8), dtype=np.float32)

        for player in range(4):
            # 手牌总数
            hand_total = 0
            for tile in range(34):
                hand_ptr = state_ptr + self._get_hand_offset(player)
                hand_total += ctypes.cast(hand_ptr + tile, ctypes.POINTER(ctypes.c_uint8))[0]

            player_obs[player, 0] = hand_total / 14.0  # 归一化

            # 副露数量
            meld_count_ptr = state_ptr + self._get_meld_count_offset(player)
            meld_count = ctypes.cast(meld_count_ptr, ctypes.POINTER(ctypes.c_int))[0]
            player_obs[player, 1] = meld_count / 4.0  # 归一化

        return player_obs

    def _encode_meld(self, meld_ptr: int, output: np.ndarray):
        """编码副露信息"""
        # 副露类型
        meld_type = ctypes.cast(meld_ptr, ctypes.POINTER(ctypes.c_uint8))[0]
        output[0] = 1.0 if meld_type == 0 else 0.0  # 吃
        output[1] = 1.0 if meld_type == 1 else 0.0  # 碰
        output[2] = 1.0 if meld_type == 2 else 0.0  # 杠

        # 牌信息
        tiles_count = ctypes.cast(meld_ptr + 4, ctypes.POINTER(ctypes.c_uint8))[0]
        for i in range(min(tiles_count, 4)):
            tile = ctypes.cast(meld_ptr + i, ctypes.POINTER(ctypes.c_uint8))[0]
            output[3 + tile] = 1.0  # one-hot编码

        # 来源玩家
        from_player = ctypes.cast(meld_ptr + 5, ctypes.POINTER(ctypes.c_int8))[0]
        if from_player >= 0:
            output[37] = from_player / 3.0  # 归一化

    # C结构体偏移量计算（需要根据实际C结构体调整）
    def _get_hand_offset(self, player: int) -> int:
        """获取手牌在C结构体中的偏移量"""
        # GameState.hands[player].counts
        return 8 + (player * 34)  # 假设wall占8字节

    def _get_meld_count_offset(self, player: int) -> int:
        """获取副露数量偏移量"""
        # GameState.meld_counts[player]
        return 8 + (4 * 34) + (player * 4)  # 手牌后是副露计数

    def _get_meld_offset(self, player: int, meld_index: int) -> int:
        """获取副露偏移量"""
        # GameState.melds[player][meld_index]
        base = 8 + (4 * 34) + (4 * 4)  # 手牌 + 副露计数
        return base + (player * 4 * 8) + (meld_index * 8)  # 假设每个meld 8字节

    def _get_discard_count_offset(self, player: int) -> int:
        """获取弃牌数量偏移量"""
        # GameState.discard_counts[player]
        base = 8 + (4 * 34) + (4 * 4) + (4 * 4 * 8)  # 手牌 + 副露计数 + 副露
        return base + (player * 4)

    def _get_discard_tile_offset(self, player: int, discard_index: int) -> int:
        """获取弃牌偏移量"""
        # GameState.discards[player][discard_index]
        base = 8 + (4 * 34) + (4 * 4) + (4 * 4 * 8) + (4 * 4)  # 手牌 + 副露计数 + 副露 + 弃牌计数
        return base + (player * 136) + discard_index

    def _get_current_player_offset(self) -> int:
        """获取当前玩家偏移量"""
        # GameState.current_player
        base = 8 + (4 * 34) + (4 * 4) + (4 * 4 * 8) + (4 * 4) + (4 * 136)
        return base

    def _get_dealer_offset(self) -> int:
        """获取庄家偏移量"""
        # GameState.dealer
        return self._get_current_player_offset() + 4

    def _get_wall_index_offset(self) -> int:
        """获取牌墙索引偏移量"""
        # GameState.wall_index
        return self._get_dealer_offset() + 4

    def _get_last_discard_offset(self) -> int:
        """获取最后弃牌偏移量"""
        # GameState.last_discard_tile
        return self._get_wall_index_offset() + 4