# mahjong_env/envs/parallel_env.py
"""
并行环境实现
多线程执行麻将环境
"""

import threading
import queue
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
import ctypes
from ..core.engine_wrapper import PyGameState
from .observation import ObservationProcessor
from .action_space import MahjongActionSpace


class ParallelMahjongEnv:
    """并行麻将环境"""

    def __init__(self, num_envs: int, obs_processor: Optional[ObservationProcessor] = None):
        self.num_envs = num_envs
        self.obs_processor = obs_processor or ObservationProcessor()
        self.action_space = MahjongActionSpace()

        # 创建多个环境实例
        self.envs = [PyGameState() for _ in range(num_envs)]
        self.states = [env.cstate for env in self.envs]  # 获取C状态指针

        # 线程池
        self.thread_pool = []
        self.task_queue = queue.Queue()
        self.result_queue = queue.Queue()

        # 启动工作线程
        self._start_workers()

    def _start_workers(self):
        """启动工作线程"""
        for i in range(min(self.num_envs, 8)):  # 最多8个线程
            thread = threading.Thread(target=self._worker_loop, daemon=True)
            thread.start()
            self.thread_pool.append(thread)

    def _worker_loop(self):
        """工作线程循环"""
        while True:
            try:
                task = self.task_queue.get()
                if task is None:  # 退出信号
                    break

                env_idx, action, player_id = task
                result = self._step_single(env_idx, action, player_id)
                self.result_queue.put((env_idx, result))

            except Exception as e:
                print(f"Worker thread error: {e}")

    def reset(self, seeds: Optional[List[int]] = None) -> Dict[str, np.ndarray]:
        """
        重置所有环境

        Args:
            seeds: 随机种子列表

        Returns:
            观察空间字典
        """
        if seeds is None:
            seeds = [i for i in range(self.num_envs)]

        # 并行重置环境
        for i, env in enumerate(self.envs):
            seed = seeds[i % len(seeds)]
            env.shuffle_and_deal(seed)

        return self._get_observations()

    def step(self, actions: List[Tuple]) -> Tuple[Dict, np.ndarray, np.ndarray, List[Dict]]:
        """
        并行执行动作

        Args:
            actions: 动作列表

        Returns:
            (observations, rewards, dones, infos)
        """
        # 提交任务到线程池
        for i, action in enumerate(actions):
            player_id = self._get_current_player(i)
            self.task_queue.put((i, action, player_id))

        # 收集结果
        results = []
        for _ in range(len(actions)):
            results.append(self.result_queue.get())

        # 排序结果
        results.sort(key=lambda x: x[0])
        _, step_results = zip(*results)

        # 解析结果
        observations = self._get_observations()
        rewards = np.array([r[0] for r in step_results], dtype=np.float32)
        dones = np.array([r[1] for r in step_results], dtype=np.bool_)
        infos = [r[2] for r in step_results]

        return observations, rewards, dones, infos

    def _step_single(self, env_idx: int, action: Tuple, player_id: int) -> Tuple[float, bool, Dict]:
        """单环境步进"""
        env = self.envs[env_idx]
        reward = 0.0
        done = False
        info = {}

        try:
            action_type, *action_args = action

            if action_type == 0:  # DISCARD
                tile = action_args[0]
                result = env.discard(player_id, tile)
                if result != 0:
                    reward = -0.1  # 无效动作惩罚

            elif action_type == 1:  # PONG
                result = env.claim_pong(player_id)
                if result != 0:
                    reward = -0.1

            elif action_type == 2:  # CHOW
                start_tile = action_args[0]
                result = env.claim_chow(player_id, start_tile)
                if result != 0:
                    reward = -0.1

            elif action_type == 3:  # KONG
                kong_type = action_args[0]
                tile = action_args[1]
                result = env.claim_kong(player_id, kong_type, tile)
                if result != 0:
                    reward = -0.1

            elif action_type == 4:  # WIN
                # 胡牌奖励
                reward = 1.0
                done = True

            # 检查游戏结束条件
            if env.wall_index >= 136:  # 牌墙耗尽
                done = True

        except Exception as e:
            print(f"Step error in env {env_idx}: {e}")
            reward = -0.1

        return reward, done, info

    def _get_observations(self) -> Dict[str, np.ndarray]:
        """获取所有环境的观察"""
        observations = {}

        # 为每个观察键预分配数组
        for key, shape in self.obs_processor.observation_shape.items():
            full_shape = (self.num_envs, 4) + shape  # (env, player, ...)
            observations[key] = np.zeros(full_shape, dtype=np.float32)

        # 并行处理观察
        for env_idx in range(self.num_envs):
            state_ptr = ctypes.addressof(self.states[env_idx].contents)

            for player_id in range(4):
                obs = self.obs_processor.state_to_observation(state_ptr, player_id)

                for key, value in obs.items():
                    observations[key][env_idx, player_id] = value

        return observations

    def _get_current_player(self, env_idx: int) -> int:
        """获取当前玩家"""
        env = self.envs[env_idx]
        # 这里需要从C状态获取当前玩家
        # 简化实现，返回0
        return 0

    def close(self):
        """关闭环境"""
        # 发送退出信号
        for _ in self.thread_pool:
            self.task_queue.put(None)

        # 等待线程结束
        for thread in self.thread_pool:
            thread.join()


class AsyncMahjongEnv(ParallelMahjongEnv):
    """异步并行环境"""

    def __init__(self, num_envs: int, **kwargs):
        super().__init__(num_envs, **kwargs)
        self.pending_tasks = {}
        self.next_task_id = 0

    def step_async(self, actions: List[Tuple]) -> List[int]:
        """异步执行动作"""
        task_ids = []

        for i, action in enumerate(actions):
            task_id = self.next_task_id
            self.next_task_id += 1

            player_id = self._get_current_player(i)
            self.task_queue.put((i, action, player_id, task_id))
            self.pending_tasks[task_id] = i
            task_ids.append(task_id)

        return task_ids

    def step_wait(self, task_ids: List[int]) -> Tuple[Dict, np.ndarray, np.ndarray, List[Dict]]:
        """等待异步动作完成"""
        results = {}

        for task_id in task_ids:
            env_idx, result = self.result_queue.get()
            results[env_idx] = result
            self.pending_tasks.pop(task_id, None)

        # 排序结果
        env_indices = sorted(results.keys())
        step_results = [results[i] for i in env_indices]

        # 解析结果
        observations = self._get_observations()
        rewards = np.array([r[0] for r in step_results], dtype=np.float32)
        dones = np.array([r[1] for r in step_results], dtype=np.bool_)
        infos = [r[2] for r in step_results]

        return observations, rewards, dones, infos