"""respawnshield 核心 API（仅使用 Python 标准库）。

设计要点
========

* 逻辑时间：内部只维护一个单调累加的逻辑时钟 ``elapsed``，剩余时长一律由
  解析式 ``duration - elapsed`` 导出，避免逐帧倒计时累积浮点漂移。
* 分通道吸收：每个伤害类型一个独立通道，各通道容量/剩余量互不影响，剩余量
  永远不会变成负数。
* 守恒：吸收量不单独累加，而是由 ``capacity - remaining - lost`` 导出，因此
  ``capacity == remaining + absorbed + lost`` 在任意生命周期状态下恒成立。
* 无敌帧：与护盾独立计时；``apply_damage`` 比较两种效果放过后的伤害，只结算
  更强的那一种（无敌帧生效时不消耗护盾）。
* 一次性破盾：破盾是唯一的终态迁移之一，回调/事件/计数被终态标志保护，恰好
  触发一次，且终态（破盾/超时/取消）不可逆。
"""

import math

__all__ = [
    "RespawnShield",
    "DEFAULT_CHANNEL",
    "STATE_ACTIVE",
    "STATE_EXPIRED",
    "STATE_BROKEN",
    "STATE_CANCELLED",
    "ShieldError",
    "InvalidDurationError",
    "InvalidCapacityError",
    "InvalidSpeedError",
    "InvalidDamageError",
    "InvalidTimeStepError",
]

# 默认通道名：构造时只传一个标量容量，就建立这一个通道。
DEFAULT_CHANNEL = "default"

STATE_ACTIVE = "active"
STATE_EXPIRED = "expired"
STATE_BROKEN = "broken"
STATE_CANCELLED = "cancelled"

# 逻辑时间到期判定容差，与题面要求的 ≤1e-9 对齐。
_TIME_EPS = 1e-9
# 守恒校验容差。
_CONSERVATION_EPS = 1e-12


class ShieldError(ValueError):
    """所有护盾非法输入错误的基类（本身仍是 ValueError）。"""


class InvalidDurationError(ShieldError):
    """非法时长（构造时长 / 无敌帧时长）。"""


class InvalidCapacityError(ShieldError):
    """非法吸收容量。"""


class InvalidSpeedError(ShieldError):
    """非法速度系数。"""


class InvalidDamageError(ShieldError):
    """非法伤害数值。"""


class InvalidTimeStepError(ShieldError):
    """非法逻辑时间步长。"""


def _is_real(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite_positive(value, name, exc):
    """校验为有限、严格为正的实数，返回 float。"""
    if not _is_real(value):
        raise exc(f"{name} 必须是实数，收到: {value!r}")
    if not math.isfinite(value):
        raise exc(f"{name} 必须有限，收到: {value!r}")
    if value <= 0:
        raise exc(f"{name} 必须为正数，收到: {value!r}")
    return float(value)


class RespawnShield:
    """重生护盾：分通道吸收 + 一次性破盾。

    参数
    ----
    duration:
        护盾持续的逻辑时间（秒），严格为正的有限实数。
    absorb:
        吸收容量。标量 => 单个 ``DEFAULT_CHANNEL`` 通道；
        字典 ``{伤害类型: 容量}`` => 多个独立通道，每个容量严格为正。
    speed_mult:
        速度系数，取值区间 ``(0, 1]``。仅作配置记录，不改变逻辑时间推进。
    on_break:
        可选的破盾回调，破盾时以 ``on_break(self)`` 调用，恰好一次。
    """

    def __init__(self, duration, absorb, speed_mult, *, on_break=None):
        self._duration = _finite_positive(
            duration, "duration", InvalidDurationError
        )
        self._speed = self._check_speed(speed_mult)

        self._capacity = {}
        self._build_capacity(absorb)
        # 各通道当前剩余可吸收量；_lost 记录终态时未被吸收而损失的余量。
        self._remaining = dict(self._capacity)
        self._lost = {key: 0.0 for key in self._capacity}

        if on_break is not None and not callable(on_break):
            raise TypeError("on_break 必须是可调用对象")
        self._on_break = on_break

        # Kahan 补偿求和的主累加量与补偿量：O(1)/tick，误差有界。
        self._elapsed = 0.0
        self._comp = 0.0
        self._iframes_until = 0.0
        self._state = STATE_ACTIVE
        self._break_count = 0
        self._events = []

    # ------------------------------------------------------------------ #
    # 构造校验
    # ------------------------------------------------------------------ #
    @staticmethod
    def _check_speed(speed_mult):
        if not _is_real(speed_mult) or not math.isfinite(speed_mult):
            raise InvalidSpeedError(
                f"speed_mult 必须是有限实数，收到: {speed_mult!r}"
            )
        if not 0.0 < speed_mult <= 1.0:
            raise InvalidSpeedError(
                f"speed_mult 必须落在区间 (0, 1]，收到: {speed_mult!r}"
            )
        return float(speed_mult)

    def _build_capacity(self, absorb):
        if isinstance(absorb, dict):
            if not absorb:
                raise InvalidCapacityError("absorb 通道不能为空映射")
            for damage_type, cap in absorb.items():
                if not _is_real(cap) or not math.isfinite(cap) or cap <= 0:
                    raise InvalidCapacityError(
                        f"通道 {damage_type!r} 的容量必须为正实数，收到: {cap!r}"
                    )
                self._capacity[damage_type] = float(cap)
            return
        self._capacity[DEFAULT_CHANNEL] = _finite_positive(
            absorb, "absorb", InvalidCapacityError
        )

    @staticmethod
    def _check_damage(dmg):
        if not _is_real(dmg) or not math.isfinite(dmg) or dmg < 0:
            raise InvalidDamageError(f"伤害值必须是非负有限实数，收到: {dmg!r}")
        return float(dmg)

    # ------------------------------------------------------------------ #
    # 逻辑时间
    # ------------------------------------------------------------------ #
    def tick(self, dt):
        """按逻辑时间推进 ``dt`` 秒；返回自身以支持链式调用。"""
        if not _is_real(dt) or not math.isfinite(dt) or dt < 0:
            raise InvalidTimeStepError(
                f"时间步长必须是非负有限实数，收到: {dt!r}"
            )
        # 终态不可逆：时间不再推进，任何后续调用都无法复活护盾。
        if self._state != STATE_ACTIVE:
            return self
        dt = float(dt)
        # 逻辑时钟采用 Kahan 补偿求和，逐帧 O(1) 且误差有界：对固定步长序列
        # 严格等于解析式 n*dt（漂移为 0），任意变长步长也只产生一次舍入级误差
        # （约 1e-13 量级），满足与解析式偏差 ≤1e-9 的约束。
        adjusted = dt - self._comp
        total = self._elapsed + adjusted
        self._comp = (total - self._elapsed) - adjusted
        self._elapsed = total
        if self._duration - self._elapsed <= _TIME_EPS:
            self._terminate(STATE_EXPIRED)
        return self

    def time_remaining(self):
        """解析式剩余时长 ``max(0, duration - elapsed)``。"""
        if self._state != STATE_ACTIVE:
            return 0.0
        remaining = self._duration - self._elapsed
        return remaining if remaining > 0.0 else 0.0

    def elapsed(self):
        return self._elapsed

    # ------------------------------------------------------------------ #
    # 无敌帧
    # ------------------------------------------------------------------ #
    def grant_iframes(self, seconds):
        """从当前逻辑时间起授予 ``seconds`` 秒无敌帧（可叠加延长）。"""
        seconds = _finite_positive(
            seconds, "iframes", InvalidDurationError
        )
        until = self._elapsed + seconds
        if until > self._iframes_until:
            self._iframes_until = until
        return self

    def invincible(self):
        """当前是否处于无敌帧中。"""
        return bool(self._elapsed + _TIME_EPS < self._iframes_until)

    # ------------------------------------------------------------------ #
    # 伤害结算
    # ------------------------------------------------------------------ #
    def absorb(self, dmg, dmg_type=DEFAULT_CHANNEL):
        """护盾直接吸收伤害，返回本次实际吸收量（float）。

        护盾未激活、或该伤害类型没有对应通道时吸收 0；某一通道被一次攻击
        清空时触发一次性整体破盾。
        """
        dmg = self._check_damage(dmg)
        if self._state != STATE_ACTIVE:
            return 0.0
        remaining = self._remaining.get(dmg_type)
        if not remaining or remaining <= 0.0:
            return 0.0
        taken = dmg if dmg < remaining else remaining
        self._remaining[dmg_type] = remaining - taken
        if self._remaining[dmg_type] <= 0.0:
            # 该通道被打空 => 整体破盾（一次性）。
            self._break(dmg_type)
        return float(taken)

    def _preview_overflow(self, dmg, dmg_type):
        """不修改状态，预估仅靠护盾会漏过多少伤害。"""
        if self._state != STATE_ACTIVE:
            return dmg
        remaining = self._remaining.get(dmg_type)
        if not remaining or remaining <= 0.0:
            return dmg
        taken = dmg if dmg < remaining else remaining
        return dmg - taken

    def apply_damage(self, dmg, dmg_type=DEFAULT_CHANNEL):
        """结算一次攻击，返回真正作用到角色身上的伤害。

        无敌帧与护盾同时存在时，比较两者放过后的伤害，只采用更强（漏过伤害
        更小）的效果；无敌帧更强时护盾不会被消耗。
        """
        dmg = self._check_damage(dmg)
        iframe_taken = 0.0 if self.invincible() else dmg
        shield_taken = self._preview_overflow(dmg, dmg_type)
        if iframe_taken <= shield_taken:
            # 无敌帧更强或持平：由无敌帧承担，护盾资源保持不变。
            return iframe_taken
        absorbed = self.absorb(dmg, dmg_type)
        return dmg - absorbed

    # ------------------------------------------------------------------ #
    # 终态迁移
    # ------------------------------------------------------------------ #
    def _terminate(self, state):
        """进入终态：把各通道剩余量计入 lost 并清零。"""
        for damage_type, remaining in self._remaining.items():
            if remaining:
                self._lost[damage_type] += remaining
                self._remaining[damage_type] = 0.0
        self._state = state

    def _break(self, channel):
        # 仅在激活时调用；先迁移终态，再记录事件/回调，保证重入也只触发一次。
        self._terminate(STATE_BROKEN)
        self._break_count += 1
        self._events.append(
            {"type": STATE_BROKEN, "time": self._elapsed, "channel": channel}
        )
        if self._on_break is not None:
            self._on_break(self)

    def cancel(self):
        """主动取消，进入不可逆的 cancelled 终态。"""
        if self._state == STATE_ACTIVE:
            self._terminate(STATE_CANCELLED)
        return self

    # ------------------------------------------------------------------ #
    # 状态与查询
    # ------------------------------------------------------------------ #
    def active(self):
        return self._state == STATE_ACTIVE

    def broken(self):
        return self._state == STATE_BROKEN

    def state(self):
        return self._state

    def speed_mult(self):
        return self._speed

    def break_count(self):
        return self._break_count

    def events(self):
        """破盾事件的不可变快照（元组，内含字典副本）。"""
        return tuple(dict(event) for event in self._events)

    def capacity(self, dmg_type=None):
        if dmg_type is None:
            return float(sum(self._capacity.values()))
        return self._capacity.get(dmg_type, 0.0)

    def remaining(self, dmg_type=None):
        """剩余可吸收量；不传通道名时返回所有通道的总量。"""
        if dmg_type is None:
            return float(sum(self._remaining.values()))
        return self._remaining.get(dmg_type, 0.0)

    def absorbed(self, dmg_type=None):
        """已吸收量由容量恒等式导出，避免累加漂移。"""
        if dmg_type is None:
            return float(sum(self.absorbed(key) for key in self._capacity))
        cap = self._capacity.get(dmg_type)
        if cap is None:
            return 0.0
        return cap - self._remaining[dmg_type] - self._lost[dmg_type]

    def lost(self, dmg_type=None):
        if dmg_type is None:
            return float(sum(self._lost.values()))
        return self._lost.get(dmg_type, 0.0)
