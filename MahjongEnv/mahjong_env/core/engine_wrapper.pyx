# mahjong_env/core/engine_wrapper.pyx
# cython: language_level=3

from libc.stdlib cimport malloc, free
from cpython.bytes cimport PyBytes_FromStringAndSize
import numpy as np
cimport numpy as np

np.import_array()

# 从 C 头文件导入数据结构和函数签名
cdef extern from "engine.h":
    # C 数据结构声明
    ctypedef struct HandCounts:
        unsigned char counts[34]
    ctypedef struct Meld:
        unsigned char type
        unsigned char tiles[4]
        unsigned char tiles_count
        signed char from_player
    ctypedef struct GameState:
        unsigned char wall[136]
        int wall_index
        HandCounts hands[4]
        unsigned char discards[4][136]
        int discard_counts[4]
        Meld melds[4][4]
        int meld_counts[4]
        int current_player
        int dealer
        int last_discard_tile
        int last_discard_player

    # C API 函数声明
    void engine_init_state(GameState * s)
    void engine_shuffle_and_deal(GameState * s, unsigned int seed)
    int engine_draw(GameState * s, int player)
    int engine_discard(GameState * s, int player, int tile)
    int engine_claim_pong(GameState * s, int player)
    int engine_claim_chow(GameState * s, int player, int start_tile)
    int engine_claim_kong(GameState * s, int player, int kong_type, int tile)
    bint engine_can_win(const HandCounts * hand, int incoming_tile)
    int engine_is_seven_pairs(const HandCounts * hand)
    int engine_is_all_pungs(const HandCounts * hand, int incoming_tile)
    int engine_is_flush(const HandCounts * hand, int incoming_tile)
    int engine_score_basic(const GameState * s, int winner, int winning_tile)
    int engine_serialize_state_json(const GameState * s, char * out, int maxlen)

# 封装 C 结构体的 Cython 扩展类
cdef class PyGameState:
    """
    麻将游戏状态的 Cython 封装类。
    负责管理底层 C GameState 结构体的内存和调用 C 核心逻辑。
    """
    cdef GameState * cstate  # 指向 C 堆上的 GameState 结构体

    def __cinit__(self):
        """
        构造函数：分配 C 内存并初始化 GameState。
        """
        self.cstate = <GameState *> malloc(sizeof(GameState))
        if not self.cstate:
            raise MemoryError("无法分配 GameState")
        # 调用 C 层的初始化函数
        engine_init_state(self.cstate)

    def __dealloc__(self):
        """
        析构函数：释放 C 内存。
        """
        if self.cstate != NULL:
            free(self.cstate)
            self.cstate = NULL

    def shuffle_and_deal(self, unsigned int seed=0):
        """
        洗牌并发牌。

        :param seed: 随机数种子（默认为 0）。
        """
        engine_shuffle_and_deal(self.cstate, seed)

    def draw(self, int player):
        """
        摸牌。从牌墙顶部为指定玩家摸一张牌。

        :param player: 摸牌的玩家编号 (0-3)。
        :return: 摸到的牌的索引 (0-33)，若牌墙空返回 -1。
        """
        return engine_draw(self.cstate, player)

    def discard(self, int player, int tile):
        """
        出牌。指定玩家打出手牌中的一张牌。

        :param player: 出牌的玩家编号 (0-3)。
        :param tile: 打出的牌的索引 (0-33)。
        :return: 0 成功，非 0 失败代码（如手上无此牌）。
        """
        return engine_discard(self.cstate, player, tile)

    def claim_pong(self, int player):
        """
        申明碰牌（Pong）。玩家对上家或最近弃牌碰。

        :param player: 碰牌的玩家编号 (0-3)。
        :return: 0 成功，非 0 失败代码。
        """
        return engine_claim_pong(self.cstate, player)

    def claim_chow(self, int player, int start_tile):
        """
        申明吃牌（Chow）。玩家吃最近弃牌。

        :param player: 吃牌的玩家编号 (0-3)。
        :param start_tile: 形成顺子的起始牌（如吃 4-5-6，则传入 4）。
        :return: 0 成功，非 0 失败代码。
        """
        return engine_claim_chow(self.cstate, player, start_tile)

    def claim_kong(self, int player, int kong_type, int tile):
        """
        申明杠牌（Kong）。

        :param player: 杠牌的玩家编号 (0-3)。
        :param kong_type: 杠的类型：0 明杠（别人弃牌），1 暗杠（手中4张），2 加杠（已有碰，补第4张）。
        :param tile: 杠的牌的索引 (0-33)。
        :return: 0 成功，非 0 失败代码。
        """
        return engine_claim_kong(self.cstate, player, kong_type, tile)

    def can_win_player(self, int player, int incoming_tile):
        """
        判断指定 player 的手牌（来自内部 state）是否能胡牌。

        :param player: 玩家编号 (0-3)。
        :param incoming_tile: 摸入/听的牌索引 (0-33)，-1 表示不考虑听牌。
        :return: bool，是否可和牌。
        """
        cdef HandCounts * h = &self.cstate.hands[player]
        return bool(engine_can_win(h, incoming_tile))

    def can_win_from_counts(self, counts, int incoming_tile):
        """
        直接使用 Python 列表 counts 来判断是否和牌（用于测试）。

        :param counts: 长度为 34 的列表/数组，表示手牌计数。
        :param incoming_tile: 摸入/听的牌索引 (0-33)，-1 表示不考虑听牌。
        :return: bool，是否可和牌。
        :raises ValueError: 如果 counts 长度或数值不符合要求。
        """
        if len(counts) != 34:
            raise ValueError("counts 长度必须为 34")
        cdef HandCounts h
        cdef int i
        for i in range(34):
            v = int(counts[i])
            if v < 0 or v > 255:  # 检查数值范围
                raise ValueError("counts 数值异常")
            h.counts[i] = <unsigned char> v
        return bool(engine_can_win(&h, incoming_tile))

    def is_seven_pairs(self, counts):
        """
        判断给定 counts 是否为七对（不带 incoming_tile，需满足 14 张）。

        :param counts: 长度为 34 的列表/数组，表示手牌计数。
        :return: bool，是否为七对。
        """
        if len(counts) != 34:
            raise ValueError("counts 长度必须为 34")
        cdef HandCounts h
        cdef int i
        for i in range(34):
            h.counts[i] = <unsigned char> int(counts[i])
        return bool(engine_is_seven_pairs(&h))

    def is_all_pungs(self, counts, int incoming_tile):
        """
        判断给定 counts 加上 incoming_tile 是否为碰碰胡（全刻子）。

        :param counts: 长度为 34 的列表/数组，表示手牌计数。
        :param incoming_tile: 摸入/听的牌索引 (0-33)，-1 表示不考虑听牌。
        :return: bool，是否为碰碰胡。
        """
        if len(counts) != 34:
            raise ValueError("counts 长度必须为 34")
        cdef HandCounts h
        cdef int i
        for i in range(34):
            h.counts[i] = <unsigned char> int(counts[i])
        return bool(engine_is_all_pungs(&h, incoming_tile))

    def is_flush(self, counts, int incoming_tile):
        """
        判断给定 counts 加上 incoming_tile 是否为清一色。

        :param counts: 长度为 34 的列表/数组，表示手牌计数。
        :param incoming_tile: 摸入/听的牌索引 (0-33)，-1 表示不考虑听牌。
        :return: bool，是否为清一色。
        """
        if len(counts) != 34:
            raise ValueError("counts 长度必须为 34")
        cdef HandCounts h
        cdef int i
        for i in range(34):
            h.counts[i] = <unsigned char> int(counts[i])
        return bool(engine_is_flush(&h, incoming_tile))

    def score_basic(self, int winner, int winning_tile):
        """
        基础计分（调用 C 层的计分示例函数）。

        :param winner: 胡牌玩家编号 (0-3)。
        :param winning_tile: 胡的牌索引 (0-33)。
        :return: 基础番数/分数。
        """
        return engine_score_basic(self.cstate, winner, winning_tile)

    def snapshot(self):
        """
        将内部 C 状态导出为 Python 字典。
        包含 current_player, dealer, hands, discards, melds 等详细信息。

        :return: 包含所有游戏状态信息的 Python 字典。
        """
        d = {}
        d['current_player'] = self.cstate.current_player
        d['dealer'] = self.cstate.dealer
        d['wall_remaining'] = 136 - self.cstate.wall_index

        # 导出 hands
        hands = []
        for p in range(4):
            # 将 C 数组转换为 Python 列表
            arr = [int(self.cstate.hands[p].counts[i]) for i in range(34)]
            hands.append(arr)
        d['hands'] = hands

        # 导出 discards
        disc = []
        for p in range(4):
            cnt = self.cstate.discard_counts[p]
            # 根据 discard_counts 截取弃牌序列
            disc.append([int(self.cstate.discards[p][i]) for i in range(cnt)])
        d['discards'] = disc

        # 导出 melds
        melds = []
        for p in range(4):
            ml = []
            for m in range(self.cstate.meld_counts[p]):
                md = self.cstate.melds[p][m]
                # 将 C Meld 结构体转换为 Python 字典
                ml.append({
                    'type': int(md.type),
                    'tiles': [int(md.tiles[i]) for i in range(md.tiles_count)],
                    'from_player': int(md.from_player)
                })
            melds.append(ml)
        d['melds'] = melds

        d['last_discard_tile'] = self.cstate.last_discard_tile
        d['last_discard_player'] = self.cstate.last_discard_player
        return d

    def export_json_bytes(self):
        """
        使用 C 层的简单 JSON 序列化函数，将状态导出为 Python bytes 对象。

        :return: 包含 JSON 格式状态信息的 bytes 对象。
        :raises MemoryError: 无法分配导出缓冲。
        :raises RuntimeError: C 序列化失败或缓冲不足。
        """
        # 预分配 64KB 缓冲
        cdef int maxlen = 65536
        cdef char * buf = <char *> malloc(maxlen)
        cdef int used
        if not buf:
            raise MemoryError("无法分配导出缓冲")
        try:
            # 调用 C 序列化函数
            used = engine_serialize_state_json(self.cstate, buf, maxlen)
            if used < 0:
                raise RuntimeError("序列化失败或缓冲不足")
            # 转换为 Python bytes
            pybytes = PyBytes_FromStringAndSize(buf, used)
            return pybytes
        finally:
            # 确保释放 C 内存
            free(buf)

    # ==================== 新增：零拷贝内存视图接口 ====================

    def get_wall_index_view(self, bool writable=False):
        """
        获取牌墙索引的numpy内存视图（零拷贝）。

        :param writable: 是否可以写入
        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [1], np.NPY_INT32, &self.cstate.wall_index
        )
        arr.flags.writeable = writable
        return arr

    def get_current_player_view(self, bool writable=False):
        """
        获取当前玩家的numpy内存视图（零拷贝）。

        :param writable: 是否可以写入
        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [1], np.NPY_INT32, &self.cstate.current_player
        )
        arr.flags.writeable = writable
        return arr

    def get_dealer_view(self, bool writable=False):
        """
        获取庄家的numpy内存视图（零拷贝）。

        :param writable: 是否可以写入
        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [1], np.NPY_INT32, &self.cstate.dealer
        )
        arr.flags.writeable = writable
        return arr

    def get_last_discard_tile_view(self, bool writable=False):
        """
        获取最后弃牌的numpy内存视图（零拷贝）。

        :param writable: 是否可以写入
        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [1], np.NPY_INT32, &self.cstate.last_discard_tile
        )
        arr.flags.writeable = writable
        return arr

    def get_last_discard_player_view(self, bool writable=False):
        """
        获取最后弃牌玩家的numpy内存视图（零拷贝）。

        :param writable: 是否可以写入
        :return: shape=(1,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [1], np.NPY_INT32, &self.cstate.last_discard_player
        )
        arr.flags.writeable = writable
        return arr

    def get_all_scalars_view(self, bool writable=False):
        """
        获取所有标量值的numpy内存视图字典（零拷贝）。

        :param writable: 是否可以写入
        :return: 包含所有标量数组的字典。
        """
        return {
            'wall_index': self.get_wall_index_view(writable),
            'current_player': self.get_current_player_view(writable),
            'dealer': self.get_dealer_view(writable),
            'last_discard_tile': self.get_last_discard_tile_view(writable),
            'last_discard_player': self.get_last_discard_player_view(writable)
        }

    def get_hand_counts_view(self, int player, bool writable=False):
        """
        获取指定玩家手牌的numpy内存视图（零拷贝）。

        :param player: 玩家编号 (0-3)。
        :param writable: 是否可以写入
        :return: shape=(34,) 的numpy数组，直接映射到C内存。
        :raises ValueError: 如果player不符合要求。
        """
        if player < 0 or player >= 4:
            raise ValueError("player 必须在 0..3")

        # 创建直接映射到C内存的numpy数组
        cdef np.ndarray[np.uint8_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [34], np.NPY_UINT8, &self.cstate.hands[player].counts[0]
        )
        # 设置数组为只读，防止意外修改
        arr.flags.writeable = writable
        return arr

    def get_all_hands_view(self, bool writable=False):
        """
        获取所有玩家手牌的numpy内存视图（零拷贝）。

        :return: shape=(4, 34) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.uint8_t, ndim=2] arr = np.PyArray_SimpleNewFromData(
            2, [4, 34], np.NPY_UINT8, &self.cstate.hands[0].counts[0]
        )
        arr.flags.writeable = writable
        return arr

    def get_discards_view(self, int player, bool writable=False):
        """
        获取指定玩家弃牌的numpy内存视图（零拷贝）。

        :param player: 玩家编号 (0-3)。
        :return: shape=(136,) 的numpy数组，直接映射到C内存。
        :raises ValueError: 如果player不符合要求。
        """
        if player < 0 or player >= 4:
            raise ValueError("player 必须在 0..3")

        cdef np.ndarray[np.uint8_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [136], np.NPY_UINT8, &self.cstate.discards[player][0]
        )
        arr.flags.writeable = writable
        return arr

    def get_all_discards_view(self, bool writable=False):
        """
        获取所有玩家弃牌的numpy内存视图（零拷贝）。

        :return: shape=(4, 136) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.uint8_t, ndim=2] arr = np.PyArray_SimpleNewFromData(
            2, [4, 136], np.NPY_UINT8, &self.cstate.discards[0][0]
        )
        arr.flags.writeable = writable
        return arr

    def get_discard_counts_view(self, bool writable=False):
        """
        获取所有玩家弃牌数量的numpy内存视图（零拷贝）。

        :return: shape=(4,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [4], np.NPY_INT32, &self.cstate.discard_counts[0]
        )
        arr.flags.writeable = writable
        return arr

    def get_wall_view(self, bool writable=False):
        """
        获取牌墙的numpy内存视图（零拷贝）。

        :return: shape=(136,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.uint8_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [136], np.NPY_UINT8, &self.cstate.wall[0]
        )
        arr.flags.writeable = writable
        return arr

    def get_meld_counts_view(self, bool writable=False):
        """
        获取所有玩家副露数量的numpy内存视图（零拷贝）。

        :return: shape=(4,) 的numpy数组，直接映射到C内存。
        """
        cdef np.ndarray[np.int32_t, ndim=1] arr = np.PyArray_SimpleNewFromData(
            1, [4], np.NPY_INT32, &self.cstate.meld_counts[0]
        )
        arr.flags.writeable = writable
        return arr

    def get_melds_view(self, int player, bool writable=False):
        """
        获取指定玩家副露的numpy内存视图（零拷贝）。

        :param player: 玩家编号 (0-3)。
        :param writable: 是否可以写入
        :return: 包含副露信息的结构化数组视图。
        :raises ValueError: 如果player不符合要求。
        """
        if player < 0 or player >= 4:
            raise ValueError("player 必须在 0..3")

        # 创建副露数组的内存视图
        cdef np.ndarray[np.uint8_t, ndim=2] types = np.PyArray_SimpleNewFromData(
            2, [4], np.NPY_UINT8, &self.cstate.melds[player][0].type
        )

        cdef np.ndarray[np.uint8_t, ndim=2] tiles = np.PyArray_SimpleNewFromData(
            2, [4, 4], np.NPY_UINT8, &self.cstate.melds[player][0].tiles[0]
        )

        cdef np.ndarray[np.uint8_t, ndim=1] tiles_count = np.PyArray_SimpleNewFromData(
            1, [4], np.NPY_UINT8, &self.cstate.melds[player][0].tiles_count
        )

        cdef np.ndarray[np.int8_t, ndim=1] from_player = np.PyArray_SimpleNewFromData(
            1, [4], np.NPY_INT8, &self.cstate.melds[player][0].from_player
        )

        # 设置只读属性
        if not writable:
            types.flags.writeable = False
            tiles.flags.writeable = False
            tiles_count.flags.writeable = False
            from_player.flags.writeable = False

        return {
            'types': types,
            'tiles': tiles,
            'tiles_count': tiles_count,
            'from_player': from_player
        }

    def get_all_melds_view(self, bool writable=False):
        """
        获取所有玩家副露的numpy内存视图（零拷贝）。

        :return: 包含所有副露信息的字典。
        """
        all_melds = {}
        for player in range(4):
            all_melds[player] = self.get_melds_view(player, writable)
        return all_melds

    def get_state_memory_view(self, bool writable=False):
        """
        获取完整游戏状态的numpy内存视图字典（零拷贝）。

        :return: 包含所有状态数组的字典，所有数组都是C内存的直接视图。
        """
        return {
            'hands': self.get_all_hands_view(writable),  # shape=(4, 34)
            'discards': self.get_all_discards_view(writable),  # shape=(4, 136)
            'discard_counts': self.get_discard_counts_view(writable),  # shape=(4,)
            'wall': self.get_wall_view(writable),  # shape=(136,)
            'meld_counts': self.get_meld_counts_view(writable),  # shape=(4,)
            'melds': self.get_all_melds_view(writable),  # 副露详细信息
        }

    def get_complete_memory_view(self, bool writable=False):
        """
        获取完整游戏状态的numpy内存视图字典（零拷贝），包含所有数组和标量。

        :param writable: 是否可以写入
        :return: 包含所有状态数组的字典，所有数据都是C内存的直接视图。
        """
        state_view = self.get_state_memory_view(writable)
        scalars_view = self.get_all_scalars_view(writable)

        # 合并字典
        complete_view = {}
        complete_view.update(state_view)
        complete_view.update(scalars_view)

        return complete_view

    def get_observation_tensor(self, int player_id, bool writable=False):
        """
        获取强化学习观察张量（零拷贝基础数据 + 少量计算）。

        :param player_id: 当前玩家ID。
        :param writable: 基础数据视图是否可写
        :return: 观察张量字典，包含零拷贝视图和计算特征。
        """
        # 获取基础零拷贝数据
        base_views = self.get_complete_memory_view(writable)

        # 构建观察张量
        obs = {}

        # 手牌特征 (34维 one-hot)
        hand_view = base_views['hands'][player_id]
        obs['hand'] = hand_view.astype(np.float32)

        # 其他玩家手牌特征 (3 * 34 = 102维)
        other_hands = []
        for i in range(4):
            if i != player_id:
                other_hands.append(base_views['hands'][i])
        obs['other_hands'] = np.concatenate(other_hands).astype(np.float32)

        # 弃牌特征 (4 * 136 = 544维，但实际使用有效部分)
        discard_counts = base_views['discard_counts']
        discards_feature = np.zeros(544, dtype=np.float32)
        offset = 0
        for i in range(4):
            count = discard_counts[i]
            discards_feature[offset:offset + count] = base_views['discards'][i][:count]
            offset += 136
        obs['discards'] = discards_feature

        # 副露特征 (4 * 4 * 6 = 96维)
        melds_feature = np.zeros(96, dtype=np.float32)
        meld_offset = 0
        for player in range(4):
            player_melds = base_views['melds'][player]
            for meld_idx in range(4):
                if meld_idx < base_views['meld_counts'][player]:
                    # 编码副露类型 (3维 one-hot)
                    meld_type = player_melds['types'][meld_idx]
                    melds_feature[meld_offset + meld_type] = 1.0
                    meld_offset += 3

                    # 编码副露牌 (34维 one-hot 的简化版)
                    tiles_count = player_melds['tiles_count'][meld_idx]
                    for tile_idx in range(min(tiles_count, 4)):
                        tile = player_melds['tiles'][meld_idx, tile_idx]
                        if tile < 34:
                            melds_feature[meld_offset + tile] = 1.0
                    meld_offset += 34

                    # 编码来源玩家 (4维 one-hot)
                    from_player = player_melds['from_player'][meld_idx]
                    if from_player >= 0 and from_player < 4:
                        melds_feature[meld_offset + from_player] = 1.0
                    meld_offset += 4
                else:
                    meld_offset += 41  # 跳过空的副露槽位 (3 + 34 + 4)

        obs['melds'] = melds_feature

        # 游戏状态特征
        state_feature = np.zeros(10, dtype=np.float32)
        state_feature[0] = base_views['current_player'] / 3.0
        state_feature[1] = base_views['dealer'] / 3.0
        state_feature[2] = (136 - base_views['wall_index']) / 136.0
        state_feature[3] = base_views['last_discard_tile'] / 33.0 if base_views['last_discard_tile'] >= 0 else 0.0
        state_feature[4] = base_views['last_discard_player'] / 3.0 if base_views['last_discard_player'] >= 0 else 0.0
        state_feature[5:9] = base_views['meld_counts'] / 4.0
        obs['game_state'] = state_feature

        return obs

    # ==================== 原有方法保持兼容 ====================

    def set_hand(self, int player, counts):
        """
        直接设置指定玩家的手牌计数（用于测试和状态恢复）。

        :param player: 玩家编号 (0-3)。
        :param counts: 长度为 34 的列表/数组，表示新的手牌计数。
        :raises ValueError: 如果 player 或 counts 不符合要求。
        """
        if player < 0 or player >= 4:
            raise ValueError("player 必须在 0..3")
        if len(counts) != 34:
            raise ValueError("counts 长度必须为 34")
        cdef int i
        for i in range(34):
            v = int(counts[i])
            if v < 0 or v > 255:
                raise ValueError("counts 数值异常")
            self.cstate.hands[player].counts[i] = <unsigned char> v

    def get_hand_counts(self, int player):
        """
        获取指定玩家的当前手牌计数（兼容原有接口）。

        :param player: 玩家编号 (0-3)。
        :return: 长度为 34 的 Python 列表，表示手牌计数。
        :raises ValueError: 如果 player 不符合要求。
        """
        if player < 0 or player >= 4:
            raise ValueError("player 必须在 0..3")
        # 将 C 数组转换为 Python 列表
        return [int(self.cstate.hands[player].counts[i]) for i in range(34)]

    # ==================== 新增：便捷属性访问 ====================

    @property
    def wall_index(self):
        """获取牌墙索引"""
        return self.cstate.wall_index

    @property
    def current_player(self):
        """获取当前玩家"""
        return self.cstate.current_player

    @property
    def dealer(self):
        """获取庄家"""
        return self.cstate.dealer

    @property
    def last_discard_tile(self):
        """获取最后弃牌"""
        return self.cstate.last_discard_tile

    @property
    def last_discard_player(self):
        """获取最后弃牌玩家"""
        return self.cstate.last_discard_player

    @property
    def wall_remaining(self):
        """获取牌墙剩余牌数"""
        return 136 - self.cstate.wall_index