# mahjong_env/envs/__init__.py
"""
麻将强化学习环境子包
提供高效的多线程训练环境，直接共享C层内存
"""

from .parallel_env import ParallelMahjongEnv, AsyncMahjongEnv
from .vectorized_env import VectorizedMahjongEnv
from .observation import ObservationProcessor
from .action_space import MahjongActionSpace

__all__ = [
    'ParallelMahjongEnv',
    'AsyncMahjongEnv',
    'VectorizedMahjongEnv',
    'ObservationProcessor',
    'MahjongActionSpace'
]