# test_mahjong_engine.py
import pytest
import json
from mahjong_env.core.interface import MahjongEngine
from mahjong_env.core.types import TILE_TYPES

MAN = 0  # 1万
PIN = 9  # 1筒
SOU = 18  # 1索
EAST = 27  # 东风
HAKU = 31  # 白板

# --- 辅助函数 ---

def to_counts(tiles_list):
    """将牌值列表转换为 34 维的计数列表"""
    counts = [0] * TILE_TYPES
    for t in tiles_list:
        if 0 <= t < TILE_TYPES:
            counts[t] += 1
    return counts

def first_tile_in_hand(hand_counts):
    """返回手中第一个非零牌索引"""
    try:
        return next(i for i, c in enumerate(hand_counts) if c > 0)
    except StopIteration:
        return None

# --- Fixtures ---

@pytest.fixture
def engine():
    """提供初始化后的 MahjongEngine"""
    return MahjongEngine(seed=42)

@pytest.fixture
def empty_engine():
    """提供空状态 engine，可自定义手牌"""
    eng = MahjongEngine(seed=1)
    eng.shuffle_and_deal(seed=0)
    return eng

# --- 基础操作测试 ---

class TestInitializationAndBasicOps:
    def test_initial_state(self, engine):
        snap = engine.snapshot()
        assert snap.dealer == 0
        assert snap.current_player == 0
        total_hands = sum(sum(h) for h in snap.hands)
        assert total_hands == 13*3 + 14
        assert snap.wall_remaining == 136 - total_hands
        assert snap.last_discard_tile == -1
        assert snap.last_discard_player == -1

    def test_draw_and_discard(self, engine):
        snap = engine.snapshot()
        player = snap.current_player
        tile_to_discard = first_tile_in_hand(snap.hands[player])
        assert tile_to_discard is not None

        # 出牌
        res = engine.discard(player, tile_to_discard)
        assert res == 0
        new_snap = engine.snapshot()
        assert new_snap.last_discard_tile == tile_to_discard
        assert new_snap.last_discard_player == player
        assert new_snap.current_player == (player + 1) % 4

        # 摸牌
        next_player = new_snap.current_player
        before_count = sum(new_snap.hands[next_player])
        tile = engine.draw(next_player)
        assert tile == -1 or 0 <= tile < TILE_TYPES
        after_count = sum(engine.snapshot().hands[next_player])
        if tile != -1:
            assert after_count == before_count + 1

    def test_draw_empty_wall(self, empty_engine):
        wall_remain = empty_engine.snapshot().wall_remaining
        for _ in range(wall_remain):
            empty_engine.draw(empty_engine.snapshot().current_player)
        assert empty_engine.snapshot().wall_remaining == 0
        assert empty_engine.draw(0) == -1

    def test_discard_invalid_tile(self, empty_engine):
        player = 0
        empty_engine.set_hand(player, to_counts([MAN + 5]))
        result = empty_engine.discard(player, HAKU)
        assert result != 0
        snap = empty_engine.snapshot()
        assert snap.current_player == player

# --- 副露测试 ---

class TestMeldOperations:
    def test_claim_pong(self, empty_engine):
        P0, P1 = 0, 1
        tile = MAN
        # P0 有 3 张 tile (用于出牌)，P1 有 3 张 tile (用于碰)
        empty_engine.set_hand(P0, to_counts([tile]*3 + [EAST]*10))
        empty_engine.set_hand(P1, to_counts([tile]*3 + [PIN]*10))

        # P0 出牌
        res_discard = empty_engine.discard(P0, tile)
        assert res_discard == 0
        # P1 碰
        res = empty_engine.claim_pong(P1)
        assert res == 0

        snap = empty_engine.snapshot()
        assert snap.current_player == P1
        # P1 原本有 3 张，碰后应剩 1 张（手中去掉两张用于碰）
        assert snap.hands[P1][tile] == 1
        assert len(snap.melds[P1]) == 1
        assert snap.melds[P1][0].type == 1  # MELD_PONG

    def test_claim_chow(self, empty_engine):
        P_prev, P0 = 3, 0
        start_tile = SOU
        discard_tile = start_tile + 2

        # 先把 P_prev 准备好要打出的牌（3索），但不要把 P0 的吃牌手牌提前设置，
        # 否则在推进轮次时 P0 可能会先打出这些牌。
        empty_engine.set_hand(P_prev, to_counts([discard_tile] + [PIN] * 12))

        # 为其他玩家（包括 P0）准备一些 filler 以免他们没有牌可打
        # 这里给 P0 一些东风作为暂时手牌，真正需要的两张牌会在 P_prev 出牌后再设置
        empty_engine.set_hand(P0, to_counts([EAST] * 14))
        empty_engine.set_hand(1, to_counts([PIN] * 14))
        empty_engine.set_hand(2, to_counts([HAKU] * 14))

        # 推动轮次到 P_prev 出牌（通过正常出牌推进 current_player）
        # 因为我们已经把每个人的手牌设为 filler，所以各玩家不会误出目标吃牌
        for _ in range(3):
            p = empty_engine.snapshot().current_player
            t = first_tile_in_hand(empty_engine.snapshot().hands[p])
            assert t is not None
            empty_engine.discard(p, t)

        # P_prev 出牌（目标牌）
        res_discard = empty_engine.discard(P_prev, discard_tile)
        assert res_discard == 0

        # （重要）现在在 P_prev 出牌之后再把 P0 的手牌替换为包含 start_tile 和 start_tile+1
        # 这样可以保证 P0 在推进轮次期间没有误打掉吃牌所需的牌
        empty_engine.set_hand(P0, to_counts([start_tile, start_tile + 1] + [EAST] * 12))

        # 验证 mid 状态：上一次弃牌记录正确
        mid_snap = empty_engine.snapshot()
        assert mid_snap.last_discard_tile == discard_tile
        assert mid_snap.last_discard_player == P_prev
        # 下家 (P0) 应该是当前玩家
        assert mid_snap.current_player == P0

        # P0 吃
        res = empty_engine.claim_chow(P0, start_tile)
        assert res == 0

        snap = empty_engine.snapshot()
        assert snap.current_player == P0
        # start_tile 和 start_tile+1 应从手牌中移除（各减少 1）
        # 我们刚刚把它们设为 count==1，所以断言为 0 是合理
        assert snap.hands[P0][start_tile] == 0
        assert snap.hands[P0][start_tile + 1] == 0
        assert len(snap.melds[P0]) == 1
        assert snap.melds[P0][0].type == 0  # MELD_CHOW
        # 可能不同实现对 tiles 顺序有不同约定，做无序比对更稳健：
        assert sorted(snap.melds[P0][0].tiles) == sorted([start_tile, start_tile + 1, discard_tile])
        assert snap.melds[P0][0].from_player == P_prev

    def test_claim_kong_an_kong(self, empty_engine):
        P = 0
        tile = HAKU
        # P 有 4 张白板用于暗杠
        empty_engine.set_hand(P, to_counts([tile]*4 + [MAN]*10))
        res = empty_engine.claim_kong(P, 1, tile)  # 暗杠
        assert res == 0

        snap = empty_engine.snapshot()
        assert snap.hands[P][tile] == 0
        assert len(snap.melds[P]) == 1
        assert snap.melds[P][0].type == 2  # MELD_KONG
        assert snap.melds[P][0].from_player == -1  # 暗杠来源为 -1

    def test_claim_kong_jia_kong(self, empty_engine):
        P, P_from = 0, 3
        tile = EAST
        # P 先准备碰的条件（手上 3 张），P_from 准备打出一张
        empty_engine.set_hand(P, to_counts([tile]*3 + [MAN]*10))
        empty_engine.set_hand(P_from, to_counts([tile] + [PIN]*12))

        # 推动轮次到 P_from 出牌
        for _ in range(3):
            p = empty_engine.snapshot().current_player
            t = first_tile_in_hand(empty_engine.snapshot().hands[p])
            assert t is not None
            empty_engine.discard(p, t)
        # P_from 出牌 tile
        res_discard = empty_engine.discard(P_from, tile)
        assert res_discard == 0

        # P 碰
        res_pong = empty_engine.claim_pong(P)
        assert res_pong == 0
        # 此时 P 的手牌中应剩下 1 张 tile（3-2）
        assert empty_engine.snapshot().hands[P][tile] == 1

        # 模拟 P 摸到第 4 张 tile（测试中直接用 set_hand 覆盖手牌以简化）
        empty_engine.set_hand(P, to_counts([tile] + [PIN]*10))  # 让 P 手中还有 1 张 tile
        # P 加杠（将之前的 pong 升级为 kong）
        res = empty_engine.claim_kong(P, 2, tile)
        assert res == 0

        snap = empty_engine.snapshot()
        # 加杠后手中 tile 应为 0
        assert snap.hands[P][tile] == 0
        assert len(snap.melds[P]) == 1
        assert snap.melds[P][0].type == 2  # MELD_KONG
        # 原始碰的来源应保持为 P_from（若引擎实现如此）
        assert snap.melds[P][0].from_player == P_from

# --- 胡牌判定测试 ---

class TestWinningCondition:
    def test_can_win_standard(self, empty_engine):
        """
        标准 4 面子 + 1 将 的示例（13 张手牌，传入听牌成为第 14 张并胡牌）。
        说明：
         - pair: 1万 x2
         - sequence: 2-3-4 万
         - sequence: 5-6-7 万
         - sequence: 7-8-9 万 (其中 7 万 重复使用一次以保证计数合法)
         - pair waiting -> 1筒 x2 (听 1筒 成为刻子)
        共 13 张，听牌为 1筒（PIN，索引 9）
        """
        tiles = [
            MAN, MAN,                          # 将：1万 x2
            MAN+1, MAN+2, MAN+3,               # 顺子 2-3-4 万
            MAN+4, MAN+5, MAN+6,               # 顺子 5-6-7 万
            MAN+6, MAN+7, MAN+8,               # 顺子 7-8-9 万 （注意 MAN+6 在这里重复一次）
            PIN, PIN                           # 听牌成对 1筒 x2，听 1筒 -> 1筒刻子
        ]  # 共 13 张
        empty_engine.set_hand(0, to_counts(tiles))

        winning_tile = PIN  # 听入 1筒（索引 9），成为刻子后完成 4 面子 1 将
        assert empty_engine.can_win(0, winning_tile) is True
        assert empty_engine.can_win(0, HAKU) is False  # 白板不可能让这个牌型胡

    def test_can_win_seven_pairs(self, empty_engine):
        """
        七对：14 张已构成 7 对，传入 incoming_tile=-1 表示手牌已是 14 张并直接判定。
        """
        tiles = [
            MAN, MAN,
            MAN+1, MAN+1,
            MAN+2, MAN+2,
            MAN+3, MAN+3,
            MAN+4, MAN+4,
            MAN+5, MAN+5,
            MAN+6, MAN+6
        ]  # 共 14 张（7 对）
        empty_engine.set_hand(0, to_counts(tiles))
        assert empty_engine.can_win(0, -1) is True

    def test_can_win_all_pungs(self, empty_engine):
        """
        碰碰胡（全刻子）示例：
         - pair: 1万 x2
         - triplet: 2万 x3
         - triplet: 3万 x3
         - triplet: 4万 x3
         - waiting: 5筒 x2 （听 5筒）
        这里给出 13 张，传入 winning_tile（5筒）判定成第 14 张并胡牌（形成 555 筒 刻子）。
        """
        tiles = [
            MAN, MAN,                          # 对子（将）
            MAN+1, MAN+1, MAN+1,               # 2万 刻
            MAN+2, MAN+2, MAN+2,               # 3万 刻
            MAN+3, MAN+3, MAN+3,               # 4万 刻
            PIN+4, PIN+4                       # 听 5筒 x2（索引 PIN+4）
        ]  # 共 13 张
        empty_engine.set_hand(0, to_counts(tiles))

        winning_tile = PIN + 4  # 5筒（索引 9+4=13），作为听入牌能形成第四个刻子
        assert empty_engine.can_win(0, winning_tile) is True


# --- 状态导出测试 ---

class TestStateExport:
    def test_export_json_consistency(self, engine):
        # 推动状态
        p = engine.snapshot().current_player
        tile = first_tile_in_hand(engine.snapshot().hands[p])
        engine.discard(p, tile)
        engine.draw((p+1)%4)
        # JSON 对比
        c_bytes = engine.engine_export_json_c()
        py_str = engine.export_json_py()
        c_data = json.loads(c_bytes.decode())
        py_data = json.loads(py_str)
        for key in ["current_player", "hands", "discards"]:
            assert c_data[key] == py_data[key]

# --- 计分测试 ---

class TestScoringAndUtilities:
    def test_score_basic(self, empty_engine):
        P = 0
        tiles = [MAN, MAN, MAN+1, MAN+2, MAN+3, MAN+4, MAN+5, MAN+6, MAN+7, MAN+7, MAN+7, EAST, EAST]
        empty_engine.set_hand(P, to_counts(tiles))
        winning_tile = MAN+7
        score = empty_engine.score_basic(P, winning_tile)
        assert isinstance(score, int)
        assert score > 0
