"""性能基准辅助模块。

放在独立模块里，避免被 pytest 的 assertion rewriting 改写热循环，从而测得
真实的运行时开销（改写会给每次循环迭代注入额外字节码）。
"""

import time

from respawnshield import RespawnShield


def run_100k_ticks(duration=1e9, dt=0.016):
    """执行 10 万次 tick，返回 (耗时秒, 最终逻辑时钟)。"""
    shield = RespawnShield(duration, 1000.0, 1.0)
    start = time.perf_counter()
    for _ in range(100_000):
        shield.tick(dt)
    elapsed = time.perf_counter() - start
    return elapsed, shield.elapsed()
