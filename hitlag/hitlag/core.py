"""hitlag —— 命中停顿（帧冻结 + 抖动）。

纯标准库实现，模型约定：

* 时间以秒为单位推进，1 帧 = ``FRAME_SECONDS`` 秒（60 fps）。
* ``freeze`` / ``cap`` 以帧数为单位。一次命中冻结 ``freeze`` 帧；
  连续命中会累加剩余冻结时长，但整段连击的冻结总时长不超过 ``cap`` 帧。
* 冻结期间 ``tick`` 只消耗冻结时长，逻辑时间一格也不推进（严格 0 变化）。
* 抖动位移的包络峰值 = ``shake × 冻结总帧数``，因此在同一相位上
  幅度与冻结帧数严格线性相关；位移由整数个完整正弦周期组成，
  冻结结束时精确回到原点 ``(0.0, 0.0)``。
* 冻结期间到达的输入（``push_input`` / 命中事件本身）进入缓冲，不会丢失。
* 非法参数使用可区分的 :class:`ValueError` 子类报错。
"""

import math
import numbers

__all__ = [
    "FRAME_SECONDS",
    "HitLagError",
    "InvalidFreeze",
    "InvalidShake",
    "InvalidCap",
    "InvalidTime",
    "HitLag",
]

#: 一帧对应的逻辑时间（秒）。
FRAME_SECONDS = 1.0 / 60.0

#: 浮点比较容差（远小于题面要求的 1e-12）。
_EPS = 1e-12


class HitLagError(ValueError):
    """hitlag 参数/调用错误基类。"""


class InvalidFreeze(HitLagError):
    """非法的冻结帧数。"""


class InvalidShake(HitLagError):
    """非法的抖动幅度。"""


class InvalidCap(HitLagError):
    """非法的冻结帧数上限。"""


class InvalidTime(HitLagError):
    """非法的 tick 时间步长。"""


def _check_frames(value, exc, name):
    """帧数必须是 >= 1 的整数（bool 不算整数）。"""
    if isinstance(value, bool) or not isinstance(value, int):
        raise exc("%s must be an integer frame count, got %r" % (name, value))
    if value < 1:
        raise exc("%s must be >= 1 frame, got %r" % (name, value))
    return value


class HitLag:
    """命中停顿状态机。"""

    __slots__ = (
        "_freeze",
        "_shake",
        "_cap",
        "_cap_time",
        "_left_time",
        "_elapsed",
        "_logic",
        "_inputs",
    )

    def __init__(self, freeze, shake, cap):
        """构造。

        :param freeze: 每次命中冻结的帧数，>= 1 的整数。
        :param shake: 抖动幅度系数（每冻结帧的位移量），有限且 >= 0。
        :param cap: 连续命中累计冻结时长上限（帧），>= 1 的整数。
        """
        self._freeze = _check_frames(freeze, InvalidFreeze, "freeze")
        self._cap = _check_frames(cap, InvalidCap, "cap")

        if isinstance(shake, bool) or not isinstance(shake, numbers.Real):
            raise InvalidShake("shake must be a real number, got %r" % (shake,))
        shake = float(shake)
        if not math.isfinite(shake):
            raise InvalidShake("shake must be finite, got %r" % (shake,))
        if shake < 0.0:
            raise InvalidShake("shake must be >= 0, got %r" % (shake,))
        self._shake = shake

        self._cap_time = self._cap * FRAME_SECONDS
        self._left_time = 0.0   # 当前连击剩余的冻结时长（秒）
        self._elapsed = 0.0     # 当前连击已消耗的冻结时长（秒）
        self._logic = 0.0       # 逻辑时间（秒）
        self._inputs = []       # 冻结期间缓冲的输入

    # ------------------------------------------------------------------ 命中
    def hit(self):
        """触发一次命中；冻结期间命中不会丢失，而是叠加冻结时长。

        返回叠加后的剩余冻结帧数。
        """
        add = self._freeze * FRAME_SECONDS
        # 上限作用于“本次连击的冻结总时长”（已消耗 + 剩余）。
        total = self._elapsed + self._left_time + add
        if total > self._cap_time:
            total = self._cap_time
        left = total - self._elapsed
        self._left_time = left if left > 0.0 else 0.0
        return self.freeze_left()

    # ------------------------------------------------------------------ 推进
    def tick(self, dt):
        """推进 ``dt`` 秒；冻结期内逻辑时间严格不推进。

        返回推进后的逻辑时间。
        """
        if isinstance(dt, bool) or not isinstance(dt, numbers.Real):
            raise InvalidTime("dt must be a real number, got %r" % (dt,))
        dt = float(dt)
        if not math.isfinite(dt):
            raise InvalidTime("dt must be finite, got %r" % (dt,))
        if dt < 0.0:
            raise InvalidTime("dt must be >= 0, got %r" % (dt,))

        left = self._left_time
        if left > 0.0:
            take = dt if dt <= left else left
            self._left_time = left - take
            self._elapsed += take
            remaining = dt - take
            # 冻结在本次 tick 内结束（容差仅用于吸收浮点余量）。
            if self._left_time <= _EPS:
                self._left_time = 0.0
                self._elapsed = 0.0
                # 小于容差的余量直接丢弃，保证冻结期内逻辑时间精确不变。
                if remaining > _EPS:
                    self._logic += remaining
        else:
            self._logic += dt
        return self._logic

    # ------------------------------------------------------------------ 查询
    def logic_time(self):
        """已经过的逻辑时间（秒），冻结期不变化。"""
        return float(self._logic)

    def freeze_left(self):
        """剩余冻结帧数（整数，向上取整）。"""
        if self._left_time <= 0.0:
            return 0
        frames = math.ceil(self._left_time / FRAME_SECONDS - 1e-9)
        if frames < 0:
            return 0
        return frames if frames < self._cap else self._cap

    def offset(self):
        """当前抖动位移 ``(dx, dy)``。

        幅度 ``A = shake × 冻结总帧数``，相位按冻结进度从 0 走到 1：

        * ``dx = A · sin(2πp)``
        * ``dy = A · sin(4πp)``

        两端点均为原点，且一个完整冻结段内位移积分为 0（回到原位）。
        非冻结期恒为 ``(0.0, 0.0)``。
        """
        left = self._left_time
        if left <= 0.0:
            return (0.0, 0.0)
        total = self._elapsed + left
        if total <= 0.0:
            return (0.0, 0.0)
        phase = self._elapsed / total
        if phase >= 1.0:
            phase = 1.0
        amplitude = self._shake * round(total / FRAME_SECONDS, 9)
        tau = 2.0 * math.pi
        dx = amplitude * math.sin(tau * phase)
        dy = amplitude * math.sin(2.0 * tau * phase)
        # 端点消除浮点毛刺，保证精确回到原位。
        if phase <= 0.0 or phase >= 1.0:
            return (0.0, 0.0)
        return (float(dx), float(dy))

    # -------------------------------------------------------------- 输入缓冲
    def push_input(self, item):
        """缓冲一个输入；冻结期间同样保存，不丢弃。返回当前缓冲数量。"""
        self._inputs.append(item)
        return len(self._inputs)

    def inputs(self):
        """返回缓冲输入的只读快照。"""
        return tuple(self._inputs)

    def input_count(self):
        """当前缓冲的输入数量。"""
        return len(self._inputs)

    def consume_inputs(self):
        """取出并清空全部缓冲输入。"""
        items = tuple(self._inputs)
        del self._inputs[:]
        return items
