# mahjong_env/core/interface.py
"""
Python 封装层：提供友好的 MahjongEngine 类，包含动作 API 与 JSON 导出
"""

from . import engine_wrapper as _ew
# 导入外部定义的数据类型，用于返回结构化的 Python 对象
from .types import StateSnapshot, MeldView
import json
from typing import List, Dict, Any
import numpy as np


class MahjongEngine:
    """
    高层 Python 接口，封装底层 C 实现。

    该类通过组合 Cython 绑定的 _ew.PyGameState 实例，
    将 C 核心功能暴露给 Python 用户，并进行必要的类型转换。
    """

    def __init__(self, seed=0):
        """
        初始化麻将引擎。

        创建底层的 Cython 状态对象，并执行初始的洗牌和发牌操作。

        :param seed: 用于洗牌的随机数种子。
        """
        self._s = _ew.PyGameState()
        self._seed = seed
        self._s.shuffle_and_deal(seed)

    def shuffle_and_deal(self, seed=0):
        """
        重新洗牌并执行发牌操作，重置游戏状态。

        :param seed: 用于洗牌的随机数种子。
        """
        self._s.shuffle_and_deal(seed)
        self._seed = seed

    def draw(self, player: int) -> int:
        """
        执行摸牌操作。

        :param player: 摸牌的玩家编号 (0-3)。
        :return: 摸到的牌值 (0-33)，如果牌墙为空返回 -1。
        """
        return self._s.draw(player)

    def discard(self, player: int, tile: int) -> int:
        """
        执行出牌操作。

        :param player: 出牌的玩家编号 (0-3)。
        :param tile: 打出的牌值 (0-33)。
        :return: 0 成功，非 0 表示操作失败（如手上没有该牌）。
        """
        return self._s.discard(player, tile)

    def claim_pong(self, player: int) -> int:
        """
        申明碰牌操作。

        :param player: 碰牌的玩家编号 (0-3)。
        :return: 0 成功，非 0 表示操作失败（如手牌不足）。
        """
        return self._s.claim_pong(player)

    def claim_chow(self, player: int, start_tile: int) -> int:
        """
        申明吃牌操作。

        :param player: 吃牌的玩家编号 (0-3)。
        :param start_tile: 形成顺子的起始牌值（如吃 4-5-6 则传 4）。
        :return: 0 成功，非 0 表示操作失败（如不是下家或牌型不匹配）。
        """
        return self._s.claim_chow(player, start_tile)

    def claim_kong(self, player: int, kong_type: int, tile: int) -> int:
        """
        申明杠牌操作（包括明杠、暗杠、加杠）。

        :param player: 杠牌的玩家编号 (0-3)。
        :param kong_type: 杠的类型 (0: 明杠, 1: 暗杠, 2: 加杠)。
        :param tile: 杠的牌值 (0-33)。
        :return: 0 成功，非 0 表示操作失败。
        """
        return self._s.claim_kong(player, kong_type, tile)

    def can_win(self, player: int, incoming_tile: int = -1) -> bool:
        """
        判断指定玩家的手牌是否可胡牌。

        :param player: 玩家编号 (0-3)。
        :param incoming_tile: 摸入/听的牌值 (0-33)，-1 表示只检查当前手牌是否为听牌状态（总数 14 张）。
        :return: 布尔值，表示是否可胡牌。
        """
        return bool(self._s.can_win_player(player, incoming_tile))

    def is_seven_pairs(self, player: int) -> bool:
        """
        判断指定玩家的手牌是否为七对。

        :param player: 玩家编号 (0-3)。
        :return: 布尔值，表示是否为七对。
        """
        counts = self._s.get_hand_counts(player)
        return bool(self._s.is_seven_pairs(counts))

    def is_all_pungs(self, player: int, incoming_tile: int = -1) -> bool:
        """
        判断指定玩家的手牌是否为碰碰胡。

        :param player: 玩家编号 (0-3)。
        :param incoming_tile: 摸入的牌值 (0-33)，-1 表示不摸牌。
        :return: 布尔值，表示是否为碰碰胡。
        """
        counts = self._s.get_hand_counts(player)
        return bool(self._s.is_all_pungs(counts, incoming_tile))

    def is_flush(self, player: int, incoming_tile: int = -1) -> bool:
        """
        判断指定玩家的手牌是否为清一色。

        :param player: 玩家编号 (0-3)。
        :param incoming_tile: 摸入的牌值 (0-33)，-1 表示不摸牌。
        :return: 布尔值，表示是否为清一色。
        """
        counts = self._s.get_hand_counts(player)
        return bool(self._s.is_flush(counts, incoming_tile))

    def set_hand(self, player: int, counts: List[int]):
        """
        （调试/测试用）直接设置指定玩家的手牌计数。

        :param player: 玩家编号 (0-3)。
        :param counts: 长度为 34 的列表/数组，表示新的手牌计数。
        """
        return self._s.set_hand(player, counts)

    def get_hand_counts(self, player: int) -> List[int]:
        """
        获取指定玩家的手牌计数。

        :param player: 玩家编号 (0-3)。
        :return: 长度为 34 的列表，表示手牌计数。
        """
        return self._s.get_hand_counts(player)

    def snapshot(self) -> StateSnapshot:
        """
        将底层的 C 状态导出为结构化的 Python 数据对象 StateSnapshot。

        此方法先调用 Cython 的 snapshot 方法获取原始字典，然后将 `melds`
        列表中的字典转换为 `MeldView` 具名元组/数据类，以提供更清晰的结构。

        :return: StateSnapshot 对象，包含完整的游戏状态信息。
        """
        d = self._s.snapshot()

        # 将原始字典 melds 转换为 MeldView 对象列表
        melds_py = []
        for p in range(len(d["melds"])):
            ml = []
            for m in d["melds"][p]:
                # 转换每个 meld 字典为 MeldView 对象
                ml.append(MeldView(type=m['type'], tiles=m['tiles'], from_player=m['from_player']))
            melds_py.append(ml)

        # 构造并返回 StateSnapshot 对象
        return StateSnapshot(
            current_player=d['current_player'],
            dealer=d['dealer'],
            wall_remaining=d['wall_remaining'],
            hands=d['hands'],
            discards=d['discards'],
            melds=melds_py,  # 使用转换后的列表
            last_discard_tile=d['last_discard_tile'],
            last_discard_player=d['last_discard_player']
        )

    def engine_export_json_c(self) -> bytes:
        """
        使用 C 层的快速 JSON 序列化功能导出状态。

        此方法速度最快，返回原始 bytes 对象。

        :return: JSON 格式的游戏状态 bytes。
        """
        return self._s.export_json_bytes()

    def export_json_py(self) -> str:
        """
        在 Python 层使用 snapshot + json.dumps 导出 JSON。

        此方法通过 Python 标准库进行序列化，更安全，结果格式更规范，返回 str。

        :return: JSON 格式的游戏状态字符串。
        """
        snap = self.snapshot()
        # 转换为字典以便序列化
        snap_dict = {
            'current_player': snap.current_player,
            'dealer': snap.dealer,
            'wall_remaining': snap.wall_remaining,
            'hands': snap.hands,
            'discards': snap.discards,
            'melds': [[{
                'type': m.type,
                'tiles': m.tiles,
                'from_player': m.from_player
            } for m in player_melds] for player_melds in snap.melds],
            'last_discard_tile': snap.last_discard_tile,
            'last_discard_player': snap.last_discard_player
        }
        # 使用 json.dumps 进行格式化输出
        return json.dumps(snap_dict, ensure_ascii=False, indent=2)

    def score_basic(self, winner: int, winning_tile: int) -> int:
        """
        调用 C 层基础计分函数（示例实现）。

        :param winner: 胡牌玩家编号 (0-3)。
        :param winning_tile: 胡的牌值 (0-33)。
        :return: 基础番数/点数。
        """
        return self._s.score_basic(winner, winning_tile)

    # ==================== 新增：零拷贝内存视图接口 ====================

    def get_wall_index_view(self) -> np.ndarray:
        """
        获取牌墙索引的numpy内存视图（零拷贝，只读）。

        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_wall_index_view(writable=False)

    def get_current_player_view(self) -> np.ndarray:
        """
        获取当前玩家的numpy内存视图（零拷贝，只读）。

        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_current_player_view(writable=False)

    def get_dealer_view(self) -> np.ndarray:
        """
        获取庄家的numpy内存视图（零拷贝，只读）。

        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_dealer_view(writable=False)

    def get_last_discard_tile_view(self) -> np.ndarray:
        """
        获取最后弃牌的numpy内存视图（零拷贝，只读）。

        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_last_discard_tile_view(writable=False)

    def get_last_discard_player_view(self) -> np.ndarray:
        """
        获取最后弃牌玩家的numpy内存视图（零拷贝，只读）。

        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_last_discard_player_view(writable=False)

    def get_all_scalars_view(self) -> Dict[str, np.ndarray]:
        """
        获取所有标量值的numpy内存视图字典（零拷贝，只读）。

        :return: 包含所有标量数组的字典。
        """
        return self._s.get_all_scalars_view(writable=False)

    def get_hand_counts_view(self, player: int) -> np.ndarray:
        """
        获取指定玩家手牌的numpy内存视图（零拷贝，只读）。

        :param player: 玩家编号 (0-3)。
        :return: shape=(34,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_hand_counts_view(player, writable=False)

    def get_all_hands_view(self) -> np.ndarray:
        """
        获取所有玩家手牌的numpy内存视图（零拷贝，只读）。

        :return: shape=(4, 34) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_all_hands_view(writable=False)

    def get_discards_view(self, player: int) -> np.ndarray:
        """
        获取指定玩家弃牌的numpy内存视图（零拷贝，只读）。

        :param player: 玩家编号 (0-3)。
        :return: shape=(136,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_discards_view(player, writable=False)

    def get_all_discards_view(self) -> np.ndarray:
        """
        获取所有玩家弃牌的numpy内存视图（零拷贝，只读）。

        :return: shape=(4, 136) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_all_discards_view(writable=False)

    def get_discard_counts_view(self) -> np.ndarray:
        """
        获取所有玩家弃牌数量的numpy内存视图（零拷贝，只读）。

        :return: shape=(4,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_discard_counts_view(writable=False)

    def get_wall_view(self) -> np.ndarray:
        """
        获取牌墙的numpy内存视图（零拷贝，只读）。

        :return: shape=(136,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_wall_view(writable=False)

    def get_meld_counts_view(self) -> np.ndarray:
        """
        获取所有玩家副露数量的numpy内存视图（零拷贝，只读）。

        :return: shape=(4,) 的numpy数组，直接映射到C内存。
        """
        return self._s.get_meld_counts_view(writable=False)

    def get_melds_view(self, player: int) -> Dict[str, np.ndarray]:
        """
        获取指定玩家副露的numpy内存视图（零拷贝，只读）。

        :param player: 玩家编号 (0-3)。
        :return: 包含副露信息的结构化数组视图。
        """
        return self._s.get_melds_view(player, writable=False)

    def get_all_melds_view(self) -> Dict[int, Dict[str, np.ndarray]]:
        """
        获取所有玩家副露的numpy内存视图（零拷贝，只读）。

        :return: 包含所有副露信息的字典。
        """
        return self._s.get_all_melds_view(writable=False)

    def get_state_memory_view(self) -> Dict[str, Any]:
        """
        获取完整游戏状态的numpy内存视图字典（零拷贝，只读）。

        :return: 包含所有状态数组的字典，所有数组都是C内存的直接视图。
        """
        return self._s.get_state_memory_view(writable=False)

    def get_complete_memory_view(self) -> Dict[str, Any]:
        """
        获取完整游戏状态的numpy内存视图字典（零拷贝，只读），包含所有数组和标量。

        :return: 包含所有状态数据的字典，所有数据都是C内存的直接视图。
        """
        return self._s.get_complete_memory_view(writable=False)

    def get_observation_tensor(self, player_id: int) -> Dict[str, np.ndarray]:
        """
        获取强化学习观察张量（零拷贝基础数据 + 少量计算）。

        :param player_id: 当前玩家ID。
        :return: 观察张量字典，包含零拷贝视图和计算特征。
        """
        return self._s.get_observation_tensor(player_id, writable=False)

    # ==================== 新增：便捷属性访问 ====================

    @property
    def current_player(self) -> int:
        """获取当前玩家编号"""
        return self._s.current_player

    @property
    def dealer(self) -> int:
        """获取庄家编号"""
        return self._s.dealer

    @property
    def wall_remaining(self) -> int:
        """获取牌墙剩余牌数"""
        return self._s.wall_remaining

    @property
    def wall_index(self) -> int:
        """获取牌墙索引"""
        return self._s.wall_index

    @property
    def last_discard_tile(self) -> int:
        """获取最后弃牌"""
        return self._s.last_discard_tile

    @property
    def last_discard_player(self) -> int:
        """获取最后弃牌玩家"""
        return self._s.last_discard_player