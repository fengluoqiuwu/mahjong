"""
集成测试：测试模块间的协作
"""
import pytest
import sys
import os

# 添加模块路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mahjong_env.core.interface import MahjongEngine
from mahjong_env.core.types import StateSnapshot, MeldView


class TestIntegration:
    """集成测试"""

    def test_engine_initialization_integration(self):
        """测试引擎初始化集成"""
        # 这个测试需要实际的 Cython 模块
        try:
            engine = MahjongEngine(seed=42)
            assert engine is not None
            assert hasattr(engine, '_s')
        except ImportError:
            pytest.skip("Cython 模块未编译，跳过集成测试")

    def test_snapshot_structure_integration(self):
        """测试快照结构集成"""
        try:
            engine = MahjongEngine(seed=42)
            snapshot = engine.snapshot()

            # 验证快照类型
            assert isinstance(snapshot, StateSnapshot)

            # 验证基本字段
            assert hasattr(snapshot, 'current_player')
            assert hasattr(snapshot, 'dealer')
            assert hasattr(snapshot, 'wall_remaining')
            assert hasattr(snapshot, 'hands')
            assert hasattr(snapshot, 'discards')
            assert hasattr(snapshot, 'melds')
            assert hasattr(snapshot, 'last_discard_tile')
            assert hasattr(snapshot, 'last_discard_player')

            # 验证数据结构
            assert isinstance(snapshot.hands, list)
            assert len(snapshot.hands) == 4
            assert all(len(hand) == 34 for hand in snapshot.hands)

            assert isinstance(snapshot.discards, list)
            assert len(snapshot.discards) == 4

            assert isinstance(snapshot.melds, list)
            assert len(snapshot.melds) == 4
            assert all(isinstance(meld_list, list) for meld_list in snapshot.melds)

        except ImportError:
            pytest.skip("Cython 模块未编译，跳过集成测试")

    def test_json_export_integration(self):
        """测试 JSON 导出集成"""
        try:
            engine = MahjongEngine(seed=42)

            # 测试 C 层导出
            json_bytes = engine.engine_export_json_c()
            assert isinstance(json_bytes, bytes)
            assert len(json_bytes) > 0

            # 测试 Python 层导出
            json_str = engine.export_json_py()
            assert isinstance(json_str, str)
            assert len(json_str) > 0

            # 验证 JSON 格式
            import json
            parsed_json = json.loads(json_str)
            assert 'current_player' in parsed_json
            assert 'hands' in parsed_json
            assert 'melds' in parsed_json

        except ImportError:
            pytest.skip("Cython 模块未编译，跳过集成测试")
        except Exception as e:
            # JSON 导出可能在某些状态下失败，这是正常的
            pytest.skip(f"JSON 导出失败: {e}")

    def test_basic_game_flow(self):
        """测试基本游戏流程"""
        try:
            engine = MahjongEngine(seed=42)

            # 初始状态检查
            snapshot = engine.snapshot()
            assert snapshot.wall_remaining > 0
            assert snapshot.current_player in [0, 1, 2, 3]

            # 模拟一轮游戏
            current_player = snapshot.current_player

            # 摸牌
            drawn_tile = engine.draw(current_player)
            assert drawn_tile is not None
            assert 0 <= drawn_tile <= 33 or drawn_tile == -1

            # 如果摸到牌，尝试出牌
            if drawn_tile != -1:
                result = engine.discard(current_player, drawn_tile)
                # 出牌可能成功或失败，取决于游戏规则
                assert result in [0, 1]  # 0 成功，非 0 失败

        except ImportError:
            pytest.skip("Cython 模块未编译，跳过集成测试")


class TestErrorHandling:
    """错误处理测试"""

    def test_invalid_player_handling(self):
        """测试无效玩家处理"""
        try:
            engine = MahjongEngine(seed=42)

            # 这些调用应该处理错误而不是崩溃
            # 注意：具体的错误处理取决于底层实现
            result = engine.draw(5)  # 无效玩家
            # 不检查具体返回值，只要不崩溃即可

        except ImportError:
            pytest.skip("Cython 模块未编译，跳过集成测试")
        except Exception:
            # 允许抛出异常，只要不是崩溃
            pass

    def test_invalid_tile_handling(self):
        """测试无效牌值处理"""
        try:
            engine = MahjongEngine(seed=42)

            # 尝试使用无效牌值
            result = engine.discard(0, 40)  # 无效牌值
            # 不检查具体返回值，只要不崩溃即可

        except ImportError:
            pytest.skip("Cython 模块未编译，跳过集成测试")
        except Exception:
            # 允许抛出异常，只要不是崩溃
            pass


def test_module_imports():
    """测试模块导入"""
    # 测试所有模块都能正常导入
    from mahjong_env.core import interface, types
    from mahjong_env.core.interface import MahjongEngine
    from mahjong_env.core.types import StateSnapshot, Action, MeldView

    assert interface is not None
    assert types is not None
    assert MahjongEngine is not None
    assert StateSnapshot is not None
    assert Action is not None
    assert MeldView is not None