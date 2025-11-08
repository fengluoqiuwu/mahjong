"""
测试高层接口模块
"""
import pytest
import sys
import os
import json
from unittest.mock import Mock, patch

# 添加模块路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mahjong_env.core.interface import MahjongEngine
from mahjong_env.core.types import StateSnapshot, MeldView


class TestMahjongEngine:
    """测试 MahjongEngine 高层接口"""

    def test_engine_initialization(self):
        """测试引擎初始化"""
        engine = MahjongEngine(seed=42)
        assert engine._seed == 42
        assert hasattr(engine, '_s')

    def test_shuffle_and_deal(self):
        """测试洗牌发牌"""
        engine = MahjongEngine(seed=42)
        original_seed = engine._seed

        engine.shuffle_and_deal(seed=100)
        assert engine._seed == 100
        assert engine._seed != original_seed

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_draw_method(self, mock_pygamestate):
        """测试摸牌方法"""
        mock_instance = Mock()
        mock_instance.draw.return_value = 15
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.draw(player=1)
        assert result == 15
        mock_instance.draw.assert_called_once_with(1)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_discard_method(self, mock_pygamestate):
        """测试出牌方法"""
        mock_instance = Mock()
        mock_instance.discard.return_value = 0
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.discard(player=2, tile=10)
        assert result == 0
        mock_instance.discard.assert_called_once_with(2, 10)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_claim_pong_method(self, mock_pygamestate):
        """测试碰牌方法"""
        mock_instance = Mock()
        mock_instance.claim_pong.return_value = 0
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.claim_pong(player=0)
        assert result == 0
        mock_instance.claim_pong.assert_called_once_with(0)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_claim_chow_method(self, mock_pygamestate):
        """测试吃牌方法"""
        mock_instance = Mock()
        mock_instance.claim_chow.return_value = 0
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.claim_chow(player=1, start_tile=5)
        assert result == 0
        mock_instance.claim_chow.assert_called_once_with(1, 5)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_claim_kong_method(self, mock_pygamestate):
        """测试杠牌方法"""
        mock_instance = Mock()
        mock_instance.claim_kong.return_value = 0
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.claim_kong(player=2, kong_type=1, tile=15)
        assert result == 0
        mock_instance.claim_kong.assert_called_once_with(2, 1, 15)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_can_win_method(self, mock_pygamestate):
        """测试胡牌判断方法"""
        mock_instance = Mock()
        mock_instance.can_win_player.return_value = True
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.can_win(player=0, incoming_tile=10)
        assert result is True
        mock_instance.can_win_player.assert_called_once_with(0, 10)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_set_hand_method(self, mock_pygamestate):
        """测试设置手牌方法"""
        mock_instance = Mock()
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        counts = [0] * 34
        counts[5] = 2
        engine.set_hand(player=1, counts=counts)

        mock_instance.set_hand.assert_called_once_with(1, counts)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_snapshot_method(self, mock_pygamestate):
        """测试快照方法"""
        # 模拟底层返回的数据
        mock_data = {
            'current_player': 1,
            'dealer': 0,
            'wall_remaining': 80,
            'hands': [[0] * 34 for _ in range(4)],
            'discards': [[] for _ in range(4)],
            'melds': [[], [], [], []],
            'last_discard_tile': -1,
            'last_discard_player': -1
        }

        mock_instance = Mock()
        mock_instance.snapshot.return_value = mock_data
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        snapshot = engine.snapshot()

        assert isinstance(snapshot, StateSnapshot)
        assert snapshot.current_player == 1
        assert snapshot.dealer == 0
        assert snapshot.wall_remaining == 80

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_snapshot_with_melds(self, mock_pygamestate):
        """测试包含副露的快照"""
        mock_meld_data = {
            'type': 1,  # MELD_PONG
            'tiles': [5, 5, 5],
            'from_player': 2
        }

        mock_data = {
            'current_player': 0,
            'dealer': 0,
            'wall_remaining': 100,
            'hands': [[0] * 34 for _ in range(4)],
            'discards': [[] for _ in range(4)],
            'melds': [[mock_meld_data], [], [], []],
            'last_discard_tile': 5,
            'last_discard_player': 2
        }

        mock_instance = Mock()
        mock_instance.snapshot.return_value = mock_data
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        snapshot = engine.snapshot()

        assert len(snapshot.melds[0]) == 1
        meld_view = snapshot.melds[0][0]
        assert isinstance(meld_view, MeldView)
        assert meld_view.type == 1
        assert meld_view.tiles == [5, 5, 5]
        assert meld_view.from_player == 2

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_engine_export_json_c(self, mock_pygamestate):
        """测试 C 层 JSON 导出"""
        mock_instance = Mock()
        mock_instance.export_json_bytes.return_value = b'{"test": "data"}'
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.engine_export_json_c()
        assert result == b'{"test": "data"}'
        mock_instance.export_json_bytes.assert_called_once()

    @patch('mahjong_env.core.interface._ew.PyGameState')
    @patch('mahjong_env.core.interface.json.dumps')
    def test_export_json_py(self, mock_json_dumps, mock_pygamestate):
        """测试 Python 层 JSON 导出"""
        mock_data = {
            'current_player': 0,
            'dealer': 0,
            'wall_remaining': 100,
            'hands': [[0] * 34 for _ in range(4)],
            'discards': [[] for _ in range(4)],
            'melds': [[], [], [], []],
            'last_discard_tile': -1,
            'last_discard_player': -1
        }

        mock_instance = Mock()
        mock_instance.snapshot.return_value = mock_data
        mock_pygamestate.return_value = mock_instance
        mock_json_dumps.return_value = '{"formatted": "json"}'

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.export_json_py()
        assert result == '{"formatted": "json"}'
        mock_instance.snapshot.assert_called_once()
        mock_json_dumps.assert_called_once_with(mock_data, ensure_ascii=False, indent=2)

    @patch('mahjong_env.core.interface._ew.PyGameState')
    def test_score_basic_method(self, mock_pygamestate):
        """测试基础计分方法"""
        mock_instance = Mock()
        mock_instance.score_basic.return_value = 8
        mock_pygamestate.return_value = mock_instance

        engine = MahjongEngine()
        engine._s = mock_instance

        result = engine.score_basic(winner=1, winning_tile=10)
        assert result == 8
        mock_instance.score_basic.assert_called_once_with(1, 10)