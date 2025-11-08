# test_utils.py
"""
麻将工具包测试
"""

import sys
import os
import time
import numpy as np
import pytest

# 添加模块路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mahjong_env.utils import *


class TestUtils:
    """工具包测试器"""

    def test_tile_utils(self):
        """测试牌工具函数"""
        # 测试牌值转换
        assert tile_to_string(0) == "1万", "1万转换错误"
        assert tile_to_string(8) == "9万", "9万转换错误"
        assert tile_to_string(9) == "1条", "1条转换错误"
        assert tile_to_string(27) == "东", "东转换错误"
        assert tile_to_string(33) == "白", "白转换错误"

        # 测试字符串转牌值
        assert string_to_tile("1万") == 0, "1万解析错误"
        assert string_to_tile("中") == 31, "中解析错误"
        assert string_to_tile("无效") == -1, "无效牌解析错误"

        # 测试花色判断
        assert get_tile_suit(0) == 0, "万花色判断错误"
        assert get_tile_suit(9) == 1, "条花色判断错误"
        assert get_tile_suit(27) == 3, "字牌花色判断错误"

        # 测试排序
        hand = [33, 0, 9, 27]  # 白, 1万, 1条, 东
        sorted_hand = sort_hand(hand)
        assert sorted_hand == [0, 9, 27, 33], "手牌排序错误"

        # 测试数量统计
        counts = count_tiles([0, 0, 1, 2, 2])
        assert counts[0] == 2, "数量统计错误"
        assert counts[1] == 1, "数量统计错误"
        assert counts[2] == 2, "数量统计错误"

        print("  牌工具函数测试通过")

    def test_hand_analyzer(self):
        """测试手牌分析器"""
        # 测试手牌：两个1万，一个2万，一个3万，其他牌
        counts = [0] * 34
        counts[0] = 2  # 1万
        counts[1] = 1  # 2万
        counts[2] = 1  # 3万
        counts[10] = 1  # 2条
        counts[20] = 1  # 2筒
        counts[27] = 1  # 东

        analyzer = HandAnalyzer(counts)

        # 测试孤张检测
        isolated = analyzer.find_isolated_tiles()
        assert 27 in isolated, "孤张字牌检测错误"
        assert 10 in isolated, "孤张数牌检测错误"

        # 测试顺子潜力
        chows = analyzer.find_potential_chows()
        assert (0, 1, 2) in chows, "顺子潜力检测错误"

        # 测试刻子潜力
        pungs = analyzer.find_potential_pungs()
        assert 0 in pungs, "刻子潜力检测错误"

        # 测试价值评估
        value_info = analyzer.calculate_hand_value()
        assert value_info['pairs_count'] == 1, "对子计数错误"
        assert value_info['chows_potential'] >= 1, "顺子潜力计数错误"

        print("  手牌分析器测试通过")

    def test_strategy_advisor(self):
        """测试策略建议器"""
        advisor = StrategyAdvisor()

        # 测试手牌
        counts = [0] * 34
        counts[0] = 1  # 1万（孤张）
        counts[1] = 2  # 2万（对子）
        counts[2] = 1  # 3万
        counts[27] = 1  # 东（孤张字牌）

        # 测试出牌建议
        suggestions = advisor.get_discard_advice(counts, game_phase="early")
        assert len(suggestions) > 0, "出牌建议为空"

        # 孤张字牌应该优先弃
        first_suggestion = suggestions[0][0]
        assert first_suggestion == 27, "出牌建议优先级错误"

        # 测试动作优先级
        actions = advisor.get_action_priority(counts, last_discard=1)  # 有人打2万
        action_names = [action[0] for action in actions]
        assert "pong" in action_names, "碰牌动作缺失"

        print("  策略建议器测试通过")

    def test_probability_calculator(self):
        """测试概率计算器"""
        calculator = ProbabilityCalculator()

        # 更新可见牌
        visible_tiles = [0, 0, 0]  # 3张1万已见
        calculator.update_visible_tiles(visible_tiles)

        # 测试单牌概率
        prob = calculator.calculate_tile_probability(0, remaining_wall=50)
        expected_prob = 1 / 50  # 剩余1张1万 / 50张牌墙
        assert abs(prob - expected_prob) < 0.01, "单牌概率计算错误"

        # 测试剩余牌估算
        remaining = calculator.estimate_remaining_tiles()
        assert remaining[0] == 1, "剩余牌估算错误"
        assert remaining[1] == 4, "未出现牌估算错误"

        print("  概率计算器测试通过")

    def test_performance(self):
        """测试性能"""
        print("  性能测试...")

        # 大量手牌分析性能测试
        start_time = time.time()

        for i in range(1000):
            # 生成随机手牌
            counts = [0] * 34
            for j in range(13):
                tile = np.random.randint(0, 34)
                counts[tile] += 1

            # 测试各种功能
            analyzer = HandAnalyzer(counts)
            analyzer.find_isolated_tiles()
            analyzer.find_potential_chows()
            analyzer.calculate_hand_value()

        end_time = time.time()
        execution_time = end_time - start_time

        print(f"  1000次手牌分析时间: {execution_time:.4f}秒")
        assert execution_time < 5.0, "性能测试未通过"

        print("  性能测试通过")

    def test_integration(self):
        """测试集成功能"""
        print("\n🔗 测试工具包集成功能...")

        # 创建一个复杂的手牌场景
        counts = [0] * 34
        # 设置一个接近听牌的手牌
        counts[0] = 1  # 1万
        counts[1] = 1  # 2万
        counts[2] = 1  # 3万
        counts[3] = 3  # 4万刻子
        counts[12] = 3  # 4条刻子
        counts[21] = 1  # 4筒
        counts[22] = 1  # 5筒
        counts[23] = 1  # 6筒

        # 使用多个工具协同分析
        analyzer = HandAnalyzer(counts)
        advisor = StrategyAdvisor()

        # 分析手牌结构
        structure = analyzer.calculate_hand_value()
        print(f"  手牌结构: {structure}")

        # 获取策略建议
        suggestions = advisor.get_discard_advice(counts)
        print(f"  出牌建议: {[tile_to_string(t) for t, _ in suggestions[:3]]}")

        print("  集成测试完成")
