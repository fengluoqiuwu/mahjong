"""
测试类型定义模块
"""
import pytest
import sys
import os

# 添加模块路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mahjong_env.core.types import (
    TILE_TYPES, COPIES, TOTAL_TILES, PLAYERS,
    ACTION_DRAW, ACTION_DISCARD, ACTION_PONG, ACTION_CHOW,
    ACTION_KONG, ACTION_WIN, ACTION_PASS,
    MELD_CHOW, MELD_PONG, MELD_KONG,
    Action, MeldView, StateSnapshot
)


class TestConstants:
    """测试常量定义"""

    def test_basic_constants(self):
        """测试基本常量"""
        assert TILE_TYPES == 34
        assert COPIES == 4
        assert TOTAL_TILES == 136
        assert PLAYERS == 4

    def test_action_constants(self):
        """测试动作常量"""
        assert ACTION_DRAW == 0
        assert ACTION_DISCARD == 1
        assert ACTION_PONG == 2
        assert ACTION_CHOW == 3
        assert ACTION_KONG == 4
        assert ACTION_WIN == 5
        assert ACTION_PASS == 6

    def test_meld_constants(self):
        """测试副露常量"""
        assert MELD_CHOW == 0
        assert MELD_PONG == 1
        assert MELD_KONG == 2


class TestAction:
    """测试 Action 数据结构"""

    def test_action_creation(self):
        """测试 Action 创建"""
        action = Action(type=ACTION_DISCARD, tile=5, from_player=1)
        assert action.type == ACTION_DISCARD
        assert action.tile == 5
        assert action.from_player == 1

    def test_action_default_from_player(self):
        """测试 Action 默认 from_player"""
        action = Action(type=ACTION_DRAW, tile=10)
        assert action.from_player == -1

    def test_action_equality(self):
        """测试 Action 相等性"""
        action1 = Action(type=ACTION_PONG, tile=15, from_player=2)
        action2 = Action(type=ACTION_PONG, tile=15, from_player=2)
        assert action1 == action2

        action3 = Action(type=ACTION_CHOW, tile=15, from_player=2)
        assert action1 != action3


class TestMeldView:
    """测试 MeldView 数据结构"""

    def test_meldview_creation(self):
        """测试 MeldView 创建"""
        tiles = [1, 2, 3]
        meld = MeldView(type=MELD_CHOW, tiles=tiles, from_player=1)
        assert meld.type == MELD_CHOW
        assert meld.tiles == [1, 2, 3]
        assert meld.from_player == 1

    def test_meldview_kong(self):
        """测试杠牌 MeldView"""
        tiles = [5, 5, 5, 5]
        meld = MeldView(type=MELD_KONG, tiles=tiles, from_player=0)
        assert meld.type == MELD_KONG
        assert len(meld.tiles) == 4


class TestStateSnapshot:
    """测试 StateSnapshot 数据结构"""

    def test_snapshot_creation(self):
        """测试 StateSnapshot 创建"""
        hands = [[0] * 34 for _ in range(4)]
        discards = [[] for _ in range(4)]
        melds = [[] for _ in range(4)]

        snapshot = StateSnapshot(
            current_player=0,
            dealer=0,
            wall_remaining=100,
            hands=hands,
            discards=discards,
            melds=melds,
            last_discard_tile=-1,
            last_discard_player=-1
        )

        assert snapshot.current_player == 0
        assert snapshot.dealer == 0
        assert snapshot.wall_remaining == 100
        assert len(snapshot.hands) == 4
        assert len(snapshot.discards) == 4
        assert len(snapshot.melds) == 4

    def test_snapshot_with_melds(self):
        """测试包含副露的 Snapshot"""
        meld = MeldView(type=MELD_PONG, tiles=[5, 5, 5], from_player=1)
        melds = [[] for _ in range(4)]
        melds[0] = [meld]

        snapshot = StateSnapshot(
            current_player=0,
            dealer=0,
            wall_remaining=100,
            hands=[[0] * 34 for _ in range(4)],
            discards=[[] for _ in range(4)],
            melds=melds,
            last_discard_tile=5,
            last_discard_player=1
        )

        assert len(snapshot.melds[0]) == 1
        assert snapshot.melds[0][0].type == MELD_PONG
        assert snapshot.last_discard_tile == 5