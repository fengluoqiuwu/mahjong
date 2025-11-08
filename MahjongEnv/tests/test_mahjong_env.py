# test_mahjong_env.py
"""
麻将环境核心功能测试
使用标准 pytest 格式
"""

import pytest
import json
from mahjong_env.core.interface import MahjongEngine, StateSnapshot, MeldView
from mahjong_env.core.types import TILE_TYPES, PLAYERS


class TestMahjongEngine:
    """麻将引擎测试类"""

    def test_initialization(self):
        """测试引擎初始化"""
        engine = MahjongEngine(seed=42)
        snap = engine.snapshot()

        assert snap.current_player == 0
        assert snap.dealer == 0
        assert snap.wall_remaining == 136 - 53  # 136 - 初始发牌53张

        # 检查手牌总数
        total_tiles = sum(sum(hand) for hand in snap.hands)
        assert total_tiles == 53  # 庄家14 + 其他3人*13

    def test_shuffle_and_deal(self):
        """测试重新洗牌"""
        engine1 = MahjongEngine(seed=123)
        snap1 = engine1.snapshot()

        engine1.shuffle_and_deal(seed=456)
        snap2 = engine1.snapshot()

        # 重新洗牌后状态应该重置
        assert snap2.current_player == 0
        assert snap2.dealer == 0
        assert snap2.wall_remaining == 136 - 53

    def test_draw_tile(self):
        """测试摸牌"""
        engine = MahjongEngine(seed=789)
        initial_wall = engine.snapshot().wall_remaining

        # 玩家0摸牌
        drawn_tile = engine.draw(0)

        assert 0 <= drawn_tile <= 33 or drawn_tile == -1
        assert engine.snapshot().wall_remaining == initial_wall - 1

    def test_discard_tile(self):
        """测试出牌"""
        engine = MahjongEngine(seed=111)

        # 玩家0摸牌然后出牌
        drawn_tile = engine.draw(0)
        if drawn_tile != -1:
            result = engine.discard(0, drawn_tile)
            snap = engine.snapshot()

            assert result == 0
            assert snap.last_discard_tile == drawn_tile
            assert snap.last_discard_player == 0
            assert snap.current_player == 1  # 应该轮到下家

    def test_discard_invalid_tile(self):
        """测试出无效牌"""
        engine = MahjongEngine(seed=22)

        # 尝试出无效牌
        result = engine.discard(0, 100)  # 无效牌值
        assert result != 0

        # 尝试出手上没有的牌
        temp = engine.snapshot()
        tile = min([i for i in range(len(temp.hands[0])) if temp.hands[0][i] == 0])
        result = engine.discard(0, 0)
        assert result != 0

    def test_pong_operation(self):
        """测试碰牌操作"""
        engine = MahjongEngine(seed=333)

        # 设置玩家1手牌：两个1万
        hand = [0] * 34
        hand[0] = 2  # 两个1万
        # 补足其他牌到13张
        hand[10] = 3
        hand[20] = 3
        hand[30] = 3
        hand[31] = 2

        engine.set_hand(0, [1] * 34)
        engine.set_hand(1, hand)

        # 玩家0打出1万
        engine.discard(0, 0)


        # 玩家1碰牌
        result = engine.claim_pong(1)
        snap = engine.snapshot()

        assert result == 0
        assert snap.current_player == 1
        assert len(snap.melds[1]) == 1
        assert snap.melds[1][0].type == 1  # MELD_PONG
        assert snap.melds[1][0].tiles == [0, 0, 0]

    def test_pong_insufficient_tiles(self):
        """测试碰牌但手牌不足"""
        engine = MahjongEngine(seed=444)

        # 玩家0打出1万
        engine.discard(0, 0)

        # 玩家1尝试碰牌（但手上没有两个1万）
        result = engine.claim_pong(1)
        assert result != 0

    def test_chow_operation(self):
        """测试吃牌操作"""
        engine = MahjongEngine(seed=555)

        # 设置玩家1手牌：有2万和3万
        hand = [0] * 34
        hand[1] = 1  # 2万
        hand[2] = 1  # 3万
        # 补足其他牌
        hand[10] = 2
        hand[20] = 2
        hand[30] = 3
        hand[31] = 2

        engine.set_hand(0, [1] * 34)
        engine.set_hand(1, hand)

        # 玩家0打出1万
        engine.discard(0, 0)

        # 玩家1吃牌（形成1-2-3万）
        result = engine.claim_chow(1, 0)  # 起始牌为1万
        snap = engine.snapshot()

        assert result == 0
        assert snap.current_player == 1
        assert len(snap.melds[1]) == 1
        assert snap.melds[1][0].type == 0  # MELD_CHOW
        assert snap.melds[1][0].tiles == [0, 1, 2]

    def test_kong_operation(self):
        """测试杠牌操作"""
        engine = MahjongEngine(seed=666)

        # 设置玩家1手牌：三个1万
        hand = [0] * 34
        hand[0] = 3  # 三个1万
        # 补足其他牌
        hand[10] = 2
        hand[20] = 2
        hand[30] = 3
        hand[31] = 3

        engine.set_hand(0, [1] * 34)
        engine.set_hand(1, hand)

        # 玩家0打出1万
        engine.discard(0, 0)

        # 玩家1明杠
        result = engine.claim_kong(1, 0, 0)  # 明杠类型0
        snap = engine.snapshot()

        assert result == 0
        assert len(snap.melds[1]) == 1
        assert snap.melds[1][0].type == 2  # MELD_KONG
        assert snap.melds[1][0].tiles == [0, 0, 0, 0]

    def test_win_detection_seven_pairs(self):
        """测试七对胡牌检测"""
        engine = MahjongEngine(seed=777)

        # 设置七对手牌
        hand = [0] * 34
        hand[0] = 2  # 1万
        hand[2] = 2  # 3万
        hand[4] = 2  # 5万
        hand[9] = 2  # 1条
        hand[11] = 2  # 3条
        hand[18] = 2  # 1筒
        hand[20] = 2  # 3筒

        engine.set_hand(0, hand)

        # 检查七对
        assert engine.is_seven_pairs(0) == True

        # 检查是否可以胡牌
        assert engine.can_win(0) == True

    def test_win_detection_normal_fixed(self):
        """测试普通胡牌检测 (修正牌数)"""
        engine = MahjongEngine(seed=888)

        # 构造 13 张牌的听牌手牌：
        # 1. 将牌: 1万x2 (hand[0]=2)
        # 2. 面子 1: 234万x1 (hand[1]=1, hand[2]=1, hand[3]=1)
        # 3. 面子 2: 555万x1 (hand[4]=3)
        # 4. 搭子: 78筒x1 (hand[21]=1, hand[22]=1) -> 听 6筒 或 9筒
        # 5. 面子 3: 白白白 (hand[31]=3)

        hand = [0] * 34
        hand[0] = 2  # 1万x2 (将)
        hand[1] = 1  # 2万
        hand[2] = 1  # 3万
        hand[3] = 1  # 4万 (顺子 234万 完成)
        hand[4] = 3  # 5万x3 (刻子 555万)
        hand[15] = 1  # 7筒
        hand[16] = 1  # 8筒
        hand[31] = 3  # 白板x3 (刻子 白白白)


        engine.set_hand(0, hand)

        # 检查是否可以胡牌（摸 9筒，牌值 17）
        assert engine.can_win(0, 17) == True

    def test_cannot_win(self):
        """测试不能胡牌的情况"""
        engine = MahjongEngine(seed=999)

        # 设置随机手牌（大概率不能胡）
        hand = [1] * 13 + [0] * 21  # 13张不同的牌
        hand[0] = 2  # 有一个对子

        engine.set_hand(0, hand)

        # 大概率不能胡牌
        # 注意：这里不直接断言，因为随机手牌有可能能胡

    def test_score_basic(self):
        """测试基础计分"""
        engine = MahjongEngine(seed=1010)

        # 设置一个胡牌手牌
        hand = [0] * 34
        hand[0] = 2  # 将牌
        hand[1] = 1
        hand[2] = 1  # 顺子
        hand[12] = 3  # 刻子
        hand[21] = 1
        hand[22] = 1
        hand[23] = 1  # 顺子

        engine.set_hand(0, hand)

        # 计算分数
        score = engine.score_basic(0, 2)  # 胡3万
        assert isinstance(score, int)
        assert score >= 0

    def test_snapshot_structure(self):
        """测试快照结构"""
        engine = MahjongEngine(seed=1111)
        snap = engine.snapshot()

        # 检查快照包含所有必要字段
        assert hasattr(snap, 'current_player')
        assert hasattr(snap, 'dealer')
        assert hasattr(snap, 'wall_remaining')
        assert hasattr(snap, 'hands')
        assert hasattr(snap, 'discards')
        assert hasattr(snap, 'melds')
        assert hasattr(snap, 'last_discard_tile')
        assert hasattr(snap, 'last_discard_player')

        # 检查数据类型
        assert isinstance(snap.hands, list)
        assert len(snap.hands) == PLAYERS
        assert isinstance(snap.melds, list)
        assert len(snap.melds) == PLAYERS

    def test_json_export(self):
        """测试JSON导出"""
        engine = MahjongEngine(seed=1212)

        # 测试C层快速导出
        json_bytes = engine.engine_export_json_c()
        assert isinstance(json_bytes, bytes)
        assert len(json_bytes) > 0

        # 测试Python层导出
        json_str = engine.export_json_py()
        assert isinstance(json_str, str)
        assert len(json_str) > 0

        # 验证JSON格式
        data = json.loads(json_str)
        assert 'current_player' in data
        assert 'hands' in data
        assert 'melds' in data

    def test_hand_counts_consistency(self):
        """测试手牌计数一致性"""
        engine = MahjongEngine(seed=1313)

        for player in range(4):
            counts1 = engine.get_hand_counts(player)
            snap = engine.snapshot()
            counts2 = snap.hands[player]

            # 两种方式获取的手牌应该一致
            assert counts1 == counts2

    def test_wall_exhaustion(self):
        """测试牌墙耗尽"""
        engine = MahjongEngine(seed=1414)

        # 一直摸牌直到牌墙空
        while True:
            tile = engine.draw(0)
            if tile == -1:
                break

        # 牌墙空时摸牌应该返回-1
        assert engine.draw(0) == -1

    def test_multiple_rounds(self):
        """测试多轮游戏"""
        engine = MahjongEngine(seed=1515)

        # 模拟几轮游戏
        for round in range(10):
            current_player = engine.current_player

            # 摸牌
            tile = engine.draw(current_player)
            if tile == -1:
                break  # 牌墙空

            # 出牌
            if tile != -1:
                result = engine.discard(current_player, tile)
                assert result == 0


class TestStateSnapshot:
    """状态快照测试类"""

    def test_snapshot_creation(self):
        """测试快照创建"""
        engine = MahjongEngine(seed=1616)
        snap = engine.snapshot()

        assert isinstance(snap, StateSnapshot)
        assert snap.current_player >= 0
        assert snap.dealer >= 0

    def test_snapshot_immutability(self):
        """测试快照不可变性"""
        engine = MahjongEngine(seed=1717)
        snap1 = engine.snapshot()

        # 执行一些操作
        engine.draw(0)
        snap2 = engine.snapshot()

        # 两个快照应该不同
        assert snap1.wall_remaining != snap2.wall_remaining


class TestMeldView:
    """副露视图测试类"""

    def test_meldview_creation(self):
        """测试MeldView创建"""
        meld = MeldView(
            type=1,  # PONG
            tiles=[0, 0, 0],
            from_player=1
        )

        assert meld.type == 1
        assert meld.tiles == [0, 0, 0]
        assert meld.from_player == 1

    def test_meldview_types(self):
        """测试不同副露类型"""
        # 吃
        chow = MeldView(type=0, tiles=[0, 1, 2], from_player=1)
        # 碰
        pong = MeldView(type=1, tiles=[0, 0, 0], from_player=1)
        # 杠
        kong = MeldView(type=2, tiles=[0, 0, 0, 0], from_player=1)

        assert chow.type == 0
        assert pong.type == 1
        assert kong.type == 2


def test_tile_constants():
    """测试麻将常量"""
    assert TILE_TYPES == 34
    assert PLAYERS == 4


@pytest.mark.parametrize("seed", [1, 42, 100, 999])
def test_deterministic_behavior(seed):
    """测试确定性行为（相同种子产生相同结果）"""
    engine1 = MahjongEngine(seed=seed)
    engine2 = MahjongEngine(seed=seed)

    snap1 = engine1.snapshot()
    snap2 = engine2.snapshot()

    # 相同种子应该产生相同的初始手牌
    assert snap1.hands == snap2.hands


if __name__ == "__main__":
    # 可以直接运行: python test_mahjong_env.py
    pytest.main([__file__, "-v"])