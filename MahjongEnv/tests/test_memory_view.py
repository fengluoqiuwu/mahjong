# test_complete_memory_views.py
"""
完整内存视图功能测试
测试所有新增的零拷贝接口
"""

import pytest
import numpy as np
from mahjong_env.core.interface import MahjongEngine


class TestCompleteMemoryViews:
    """完整内存视图功能测试类"""

    def test_scalar_views_basic(self):
        """测试标量值视图基础功能"""
        engine = MahjongEngine(seed=42)

        # 测试各个标量视图
        wall_index_view = engine.get_wall_index_view()
        current_player_view = engine.get_current_player_view()
        dealer_view = engine.get_dealer_view()
        last_discard_tile_view = engine.get_last_discard_tile_view()
        last_discard_player_view = engine.get_last_discard_player_view()

        # 检查形状和类型
        assert wall_index_view.shape == (1,)
        assert wall_index_view.dtype == np.int32
        assert wall_index_view.flags.writeable == False

        assert current_player_view.shape == (1,)
        assert current_player_view.dtype == np.int32
        assert current_player_view.flags.writeable == False

        assert dealer_view.shape == (1,)
        assert dealer_view.dtype == np.int32
        assert dealer_view.flags.writeable == False

        assert last_discard_tile_view.shape == (1,)
        assert last_discard_tile_view.dtype == np.int32
        assert last_discard_tile_view.flags.writeable == False

        assert last_discard_player_view.shape == (1,)
        assert last_discard_player_view.dtype == np.int32
        assert last_discard_player_view.flags.writeable == False

    def test_scalar_views_data_consistency(self):
        """测试标量值视图数据一致性"""
        engine = MahjongEngine(seed=123)

        # 验证数据一致性
        wall_index_view = engine.get_wall_index_view()
        current_player_view = engine.get_current_player_view()
        dealer_view = engine.get_dealer_view()

        assert wall_index_view[0] == engine.wall_index
        assert current_player_view[0] == engine.current_player
        assert dealer_view[0] == engine.dealer

    def test_all_scalars_view(self):
        """测试所有标量值视图字典"""
        engine = MahjongEngine(seed=456)

        scalars_view = engine.get_all_scalars_view()

        # 检查包含所有必要的键
        expected_keys = {
            'wall_index', 'current_player', 'dealer',
            'last_discard_tile', 'last_discard_player'
        }
        assert set(scalars_view.keys()) == expected_keys

        # 检查所有数组的形状和类型
        for key, array in scalars_view.items():
            assert array.shape == (1,)
            assert array.dtype == np.int32
            assert array.flags.writeable == False

        # 验证数据一致性
        assert scalars_view['wall_index'][0] == engine.wall_index
        assert scalars_view['current_player'][0] == engine.current_player
        assert scalars_view['dealer'][0] == engine.dealer

    def test_complete_memory_view_structure(self):
        """测试完整内存视图结构"""
        engine = MahjongEngine(seed=789)

        complete_view = engine.get_complete_memory_view()

        # 检查包含所有必要的键
        expected_keys = {
            'hands', 'discards', 'discard_counts', 'wall',
            'meld_counts', 'melds', 'wall_index', 'current_player',
            'dealer', 'last_discard_tile', 'last_discard_player'
        }
        assert set(complete_view.keys()) == expected_keys

        # 检查数组类型和形状
        assert complete_view['hands'].shape == (4, 34)
        assert complete_view['discards'].shape == (4, 136)
        assert complete_view['discard_counts'].shape == (4,)
        assert complete_view['wall'].shape == (136,)
        assert complete_view['meld_counts'].shape == (4,)
        assert complete_view['wall_index'].shape == (1,)
        assert complete_view['current_player'].shape == (1,)
        assert complete_view['dealer'].shape == (1,)
        assert isinstance(complete_view['melds'], dict)

    def test_complete_memory_view_data_consistency(self):
        """测试完整内存视图数据一致性"""
        engine = MahjongEngine(seed=1010)

        complete_view = engine.get_complete_memory_view()
        snap = engine.snapshot()

        # 验证标量数据一致性
        assert complete_view['wall_index'][0] == 136 - snap.wall_remaining
        assert complete_view['current_player'][0] == snap.current_player
        assert complete_view['dealer'][0] == snap.dealer
        assert complete_view['last_discard_tile'][0] == snap.last_discard_tile
        assert complete_view['last_discard_player'][0] == snap.last_discard_player

        # 验证数组数据一致性
        for player in range(4):
            hand_counts = engine.get_hand_counts(player)
            assert np.array_equal(complete_view['hands'][player], hand_counts)

    def test_scalar_memory_sharing(self):
        """测试标量值的内存共享特性"""
        engine = MahjongEngine(seed=1111)

        # 获取标量视图
        wall_index_view = engine.get_wall_index_view()
        current_player_view = engine.get_current_player_view()

        original_wall_index = wall_index_view[0]
        original_current_player = current_player_view[0]

        engine.draw(0)
        engine.discard(0, 1)

        # 视图应该反映底层变化
        assert wall_index_view[0] == original_wall_index + 1
        assert current_player_view[0] == (original_current_player + 1) % 4

    def test_complete_view_integration(self):
        """测试完整视图集成"""
        engine = MahjongEngine(seed=1212)

        # 获取完整视图
        complete_view = engine.get_complete_memory_view()

        # 验证所有数据的一致性
        assert complete_view['wall_index'][0] == engine.wall_index
        assert complete_view['current_player'][0] == engine.current_player
        assert complete_view['dealer'][0] == engine.dealer

        # 验证数组数据
        for player in range(4):
            hand_counts = engine.get_hand_counts(player)
            assert np.array_equal(complete_view['hands'][player], hand_counts)

        # 验证副露数据结构
        melds_view = complete_view['melds']
        assert isinstance(melds_view, dict)
        assert set(melds_view.keys()) == {0, 1, 2, 3}

        for player in range(4):
            player_melds = melds_view[player]
            expected_keys = {'types', 'tiles', 'tiles_count', 'from_player'}
            assert set(player_melds.keys()) == expected_keys

    def test_mixed_interface_usage(self):
        """测试混合接口使用"""
        engine = MahjongEngine(seed=1313)

        # 混合使用属性访问和内存视图
        wall_index_property = engine.wall_index
        wall_index_view = engine.get_wall_index_view()

        current_player_property = engine.current_player
        current_player_view = engine.get_current_player_view()

        # 数据应该一致
        assert wall_index_property == wall_index_view[0]
        assert current_player_property == current_player_view[0]

        # 混合使用完整视图和单个视图
        complete_view = engine.get_complete_memory_view()
        all_hands_view = engine.get_all_hands_view()

        assert np.array_equal(complete_view['hands'], all_hands_view)

    def test_readonly_enforcement_all_views(self):
        """测试所有视图的只读属性强制"""
        engine = MahjongEngine(seed=1414)

        # 获取各种视图
        scalar_views = [
            engine.get_wall_index_view(),
            engine.get_current_player_view(),
            engine.get_dealer_view(),
            engine.get_last_discard_tile_view(),
            engine.get_last_discard_player_view()
        ]

        array_views = [
            engine.get_all_hands_view(),
            engine.get_all_discards_view(),
            engine.get_discard_counts_view(),
            engine.get_wall_view(),
            engine.get_meld_counts_view()
        ]

        # 验证所有视图都是只读的
        for view in scalar_views + array_views:
            assert view.flags.writeable == False

        # 尝试修改应该失败
        with pytest.raises(ValueError, match="assignment destination is read-only"):
            engine.get_wall_index_view()[0] = 100

        with pytest.raises(ValueError, match="assignment destination is read-only"):
            engine.get_all_hands_view()[0, 0] = 1

    def test_complete_view_after_state_change(self):
        """测试状态变化后的完整视图"""
        engine = MahjongEngine(seed=1515)

        # 获取初始视图
        initial_view = engine.get_complete_memory_view()
        initial_wall_index = initial_view['wall_index'][0]

        # 执行游戏操作
        engine.draw(0)
        engine.discard(0, 4)

        # 获取新视图
        new_view = engine.get_complete_memory_view()

        # 验证视图反映了状态变化
        assert new_view['wall_index'][0] == initial_wall_index + 1  # 摸了一张牌
        assert new_view['last_discard_tile'][0] == 4
        assert new_view['last_discard_player'][0] == 0

        # 弃牌数组应该有变化
        assert new_view['discard_counts'][0] == 1
        assert new_view['discards'][0][0] == 4

    def test_observation_tensor_with_complete_view(self):
        """测试使用完整视图生成观察张量"""
        engine = MahjongEngine(seed=1616)

        # 获取观察张量
        obs = engine.get_observation_tensor(0)

        # 获取完整视图用于验证
        complete_view = engine.get_complete_memory_view()

        # 验证观察张量使用了正确的数据
        expected_hand = complete_view['hands'][0].astype(np.float32)
        assert np.array_equal(obs['hand'], expected_hand)

        # 验证游戏状态特征使用了正确的标量值
        assert obs['game_state'][0] == complete_view['current_player'][0] / 3.0
        assert obs['game_state'][1] == complete_view['dealer'][0] / 3.0
        assert np.abs(obs['game_state'][2] - (136 - complete_view['wall_index'][0]) / 136.0) < 1e-5

    def test_performance_complete_view(self):
        """测试完整视图的性能"""
        engine = MahjongEngine(seed=1717)

        import time

        # 测试完整视图的性能
        start_time = time.time()
        for _ in range(1000):
            complete_view = engine.get_complete_memory_view()
            # 使用各种数据
            _ = complete_view['hands'].sum()
            _ = complete_view['wall_index'][0]
            _ = complete_view['current_player'][0]
        complete_view_time = time.time() - start_time

        # 测试单独视图的性能
        start_time = time.time()
        for _ in range(1000):
            hands_view = engine.get_all_hands_view()
            wall_index_view = engine.get_wall_index_view()
            current_player_view = engine.get_current_player_view()
            # 使用各种数据
            _ = hands_view.sum()
            _ = wall_index_view[0]
            _ = current_player_view[0]
        separate_views_time = time.time() - start_time

        print(f"完整视图时间: {complete_view_time:.4f}s")
        print(f"单独视图时间: {separate_views_time:.4f}s")

        # 确保在合理时间内完成
        assert complete_view_time < 2.0
        assert separate_views_time < 2.0


def test_edge_cases_complete_views():
    """测试完整视图的边界情况"""
    engine = MahjongEngine(seed=1818)

    # 测试初始状态
    complete_view = engine.get_complete_memory_view()

    # 最后弃牌应该为-1（无效值）
    assert complete_view['last_discard_tile'][0] == -1
    assert complete_view['last_discard_player'][0] == -1

    # 牌墙索引应该在合理范围内
    assert 0 <= complete_view['wall_index'][0] <= 136

    # 当前玩家和庄家应该在0-3范围内
    assert 0 <= complete_view['current_player'][0] <= 3
    assert 0 <= complete_view['dealer'][0] <= 3


def test_memory_efficiency():
    """测试内存效率（零拷贝特性）"""
    engine = MahjongEngine(seed=1919)

    import psutil
    import os

    # 获取初始内存使用
    process = psutil.Process(os.getpid())
    initial_memory = process.memory_info().rss

    # 创建大量视图
    views = []
    for _ in range(1000):
        complete_view = engine.get_complete_memory_view()
        views.append(complete_view)

    # 获取最终内存使用
    final_memory = process.memory_info().rss
    memory_increase = final_memory - initial_memory

    print(f"内存增加: {memory_increase / 1024 / 1024:.2f} MB")

    # 由于是零拷贝，内存增加应该很小
    # 注意：这个测试可能受Python垃圾回收影响，主要验证功能正确性
    assert memory_increase < 100 * 1024 * 1024  # 小于100MB


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v"])