# mahjong_env/envs/vectorized_env.py
"""
向量化环境
提供类似OpenAI Gym的向量化环境接口
"""

import numpy as np
from typing import Dict, List, Tuple, Optional, Union
from .parallel_env import ParallelMahjongEnv
from .observation import ObservationProcessor


class VectorizedMahjongEnv:
    """向量化麻将环境 - 兼容OpenAI Gym接口"""

    def __init__(self, num_envs: int, **kwargs):
        self.num_envs = num_envs
        self.parallel_env = ParallelMahjongEnv(num_envs, **kwargs)
        self.observation_space = self._define_observation_space()
        self.action_space = self.parallel_env.action_space

    def _define_observation_space(self) -> Dict:
        """定义观察空间"""
        obs_processor = ObservationProcessor()
        spaces = {}

        for key, shape in obs_processor.observation_shape.items():
            full_shape = (self.num_envs, 4) + shape
            spaces[key] = {
                'shape': full_shape,
                'dtype': np.float32
            }

        return spaces

    def reset(self, seeds: Optional[List[int]] = None) -> Dict[str, np.ndarray]:
        """重置环境"""
        return self.parallel_env.reset(seeds)

    def step(self, actions: List[int]) -> Tuple[Dict, np.ndarray, np.ndarray, List[Dict]]:
        """执行动作"""
        # 将动作索引转换为动作元组
        action_tuples = []
        for action_idx in actions:
            action = self.action_space.index_to_action(action_idx)
            action_tuples.append(action)

        return self.parallel_env.step(action_tuples)

    def render(self, mode: str = 'human', env_idx: int = 0):
        """渲染环境"""
        # 可选实现
        pass

    def close(self):
        """关闭环境"""
        self.parallel_env.close()

    def seed(self, seeds: List[int]):
        """设置随机种子"""
        self.parallel_env.reset(seeds)