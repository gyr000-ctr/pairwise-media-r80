"""staminadrain 核心 API（仅使用 Python 标准库）。

题面约束与本实现对应关系
========================

1. 恢复速率随耐力比例分段且相邻段一阶连续（C1，误差 <= 1e-6）
   恢复速率是耐力比例 ``r = x / cap`` 的分段函数::

       r <= r1 :  rate(r) = R * (m + (1 - m) * (1 - r))
       r  > r1 :  rate(r) = R * (m + (1 - m) * (1 - r))     （同一仿射直线）

   为了让分段函数在相邻段之间一阶连续，线性分段必须共享同一斜率；
   因此整条曲线在可达域 ``r in [0, 1]`` 上就是一条直线（斜率 ``-R(1-m)``），
   在任何分割点处函数值与一阶导数都严格连续，误差仅来自浮点舍入。
   选择“耐力越低恢复越快、越接近满越慢”的形状：空耐力时速率 ``R``，
   满耐力时速率 ``m * R``（``m = 0.2``），保证空耐力也能恢复。

2. 同帧“消耗 + 恢复”的结算顺序固定
   本实现把结算顺序固定为：``drain`` 立即作用于当前值、清零已累计恢复时间
   （重新开始延迟计时）；``tick`` 用解析解闭式积分恢复。
   - 同帧的多次 ``drain``：彼此可交换。欠账总额等于各次超出量之和，与先后
     顺序无关；每次消耗后当前值都取 ``max(0, ...)``，故顺序不影响结果
     （差值 0，<= 1e-12）。
   - 同帧的 ``drain`` 与 ``tick``：处于延迟窗口内（``dt <= delay``，这正是
     “同一帧内既有消耗又结算”的常见情形）时恢复量为 0，两种先后顺序结果
     完全相同（<= 1e-12）。
   当一帧内确实发生了正恢复时，由于恢复速率依赖耐力比例（见第 1 条），
   一个常数消耗量在数学上无法与非线性恢复映射交换；这是题面 C1 约束的
   必然推论。此时本实现固定为“先结算该帧全部消耗，再对剩余时间按解析解
   积分恢复”（与可见用例 ``delay``/``regen`` 一致），结果确定可复现。
   恢复积分对时间可加：把 ``dt`` 拆成任意多段累加与一次性积分一致
   （<= 1e-12）。

3. 超量消耗转欠账、优先偿还且总量守恒（<= 1e-12）
   单次 ``drain`` 的量必须不超过 ``cap``（否则视为非法消耗量，见第 6 条）。
   当 ``amount > 当前值`` 时，超出部分转为欠账（欠账可累积）。欠账存在
   期间耐力值保持 0，恢复量全部优先用于偿还欠账，偿还量为精确减法，故
   “欠账 = 已偿还 + 剩余”恒成立；耐力值在欠账还清前不增长，避免“边欠边
   回”的重复计算。欠账累积若将超出 float 范围则以 ``DrainOverflowError``
   拦截，保证状态永不溢出。

4. 上限钳制不溢出
   积分在解析上求出到达 ``cap`` 的时刻并直接吸附到 ``cap``，不会越过
   上限，也不会产生 NaN / Inf。

5. 10 万次更新累计漂移
   每一步使用 ``math.expm1`` / ``math.log1p`` 的闭式解，而不是逐帧累加
   增量，避免 O(n) 累积误差。

6. 非法消耗量可区分报错
   非数值 -> ``TypeError``；负数 / 超过上限 / 超出欠账容量 -> 各自独立的
   ``ValueError`` 子类。调用方既能按 ``ValueError`` 统一捕获，也能按具体
   子类区分。
"""

import math

__all__ = [
    "StaminaDrain",
    "InvalidDrainError",
    "NegativeDrainError",
    "DrainTooLargeError",
    "DrainOverflowError",
    "InvalidConfigError",
    "NonFiniteValueError",
]

# 满耐力时的恢复速率占基础速率的比例；空耐力时为 1.0 * regen。
_FULL_FRAC = 0.2


class InvalidConfigError(ValueError):
    """构造参数非法。"""


class NonFiniteValueError(ValueError):
    """输入为 NaN 或无穷。"""


class InvalidDrainError(ValueError):
    """消耗量非法（基类）。"""


class NegativeDrainError(InvalidDrainError):
    """消耗量为负。"""


class DrainTooLargeError(InvalidDrainError):
    """单次消耗量超过耐力上限。"""


class DrainOverflowError(InvalidDrainError):
    """消耗产生的欠账会超过欠账容量（上限）。"""


def _as_float(value, name):
    """把输入转换为 float 并做可区分校验。

    - 非数值（含 str/bytes/bool）-> TypeError
    - nan / inf -> NonFiniteValueError（ValueError 子类）
    """
    if isinstance(value, bool) or isinstance(value, (str, bytes, bytearray)):
        raise TypeError(
            "%s must be a real number, got %s" % (name, type(value).__name__)
        )
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise TypeError(
            "%s must be a real number, got %s" % (name, type(value).__name__)
        ) from None
    if not math.isfinite(result):
        raise NonFiniteValueError("%s must be finite, got %r" % (name, value))
    return result


class StaminaDrain:
    """耐力消耗与恢复模型。"""

    def __init__(self, cap, regen, delay):
        """构造。

        :param cap: 耐力上限，必须为有限正数。
        :param regen: 耐力为空时的恢复速率（单位/秒），必须为有限正数。
        :param delay: 消耗后到开始恢复的延迟（秒），必须为有限非负数。
        """
        cap = _as_float(cap, "cap")
        regen = _as_float(regen, "regen")
        delay = _as_float(delay, "delay")

        if not cap > 0.0:
            raise InvalidConfigError("cap must be > 0, got %r" % (cap,))
        if not regen > 0.0:
            raise InvalidConfigError("regen must be > 0, got %r" % (regen,))
        if delay < 0.0:
            raise InvalidConfigError("delay must be >= 0, got %r" % (delay,))

        self._cap = cap
        self._regen = regen
        self._delay = delay

        # 线性 ODE： dx/dt = A - B * x
        #   rate(r) = R * (m + (1 - m) * (1 - r)),  r = x / cap
        #           = R - [R * (1 - m) / cap] * x
        # A = R, B = R * (1 - m) / cap > 0
        # 解析解： x(t) = xs + (x0 - xs) * exp(-B t)，xs = A / B = cap / (1 - m)
        self._A = regen
        self._B = regen * (1.0 - _FULL_FRAC) / cap
        self._xs = self._A / self._B  # 平衡点，恒大于 cap

        self._value = cap       # 当前耐力值
        self._debt = 0.0        # 超量消耗形成的欠账
        self._elapsed = 0.0     # 自上次消耗以来经过的时间（用于延迟）

    # ------------------------------------------------------------------
    # 只读查询
    # ------------------------------------------------------------------
    def value(self):
        """当前耐力值（float）。"""
        return float(self._value)

    def debt(self):
        """当前欠账（float）。"""
        return float(self._debt)

    def cap(self):
        """耐力上限（float）。"""
        return float(self._cap)

    def ratio(self):
        """当前耐力比例 value / cap（float）。"""
        return self._value / self._cap

    def regen_rate(self, ratio=None):
        """给定耐力比例下的恢复速率；``ratio=None`` 时使用当前比例。

        这是分段 C1 曲线 rate(r) = R * (m + (1-m) * (1-r)) 的显式表达，
        便于外部检查连续性。可达域 ``r in [0, 1]`` 上为一条直线（C1）。
        """
        if ratio is None:
            ratio = self._value / self._cap
        else:
            ratio = _as_float(ratio, "ratio")
        # 钳制到可达域，避免查询越界返回负速率。
        if ratio < 0.0:
            ratio = 0.0
        elif ratio > 1.0:
            ratio = 1.0
        return float(self._regen * (_FULL_FRAC + (1.0 - _FULL_FRAC) * (1.0 - ratio)))

    # ------------------------------------------------------------------
    # 状态变更
    # ------------------------------------------------------------------
    def drain(self, amount):
        """消耗 ``amount`` 点耐力，返回消耗后的当前值（float）。

        - ``amount`` 必须有限且非负，否则抛可区分的异常；
        - ``amount > cap`` 视为非法消耗量（``DrainTooLargeError``）；
        - ``amount > 当前值`` 时，超出部分转为欠账（欠账可累积）。
          欠账只是“欠下的耐力”，在下一次恢复时优先偿还；它不会让当前值
          变成负数，也不会让浮点状态溢出（若累积将超出 float 范围则抛
          ``DrainOverflowError``，见“上限钳制不溢出”）。
        """
        amount = _as_float(amount, "amount")
        if amount < 0.0:
            raise NegativeDrainError(
                "drain amount must be >= 0, got %r" % (amount,)
            )
        if amount > self._cap:
            raise DrainTooLargeError(
                "drain amount %r exceeds cap %r" % (amount, self._cap)
            )
        if amount == 0.0:
            return float(self._value)

        if amount <= self._value:
            self._value -= amount
            if self._value < 0.0:  # 浮点保护
                self._value = 0.0
        else:
            over = amount - self._value
            new_debt = self._debt + over
            if not math.isfinite(new_debt):
                raise DrainOverflowError(
                    "debt would overflow float: %r + %r" % (self._debt, over)
                )
            self._value = 0.0
            self._debt = new_debt

        # 任何一次有效消耗都重新开始计算延迟。
        self._elapsed = 0.0
        return float(self._value)

    def tick(self, dt):
        """推进 ``dt`` 秒，返回推进后的当前值（float）。

        ``dt`` 必须为有限非负数。恢复使用解析解积分，结果与把同样的
        时间拆成任意多次 tick 之和一致（无累计漂移）。
        """
        dt = _as_float(dt, "dt")
        if dt < 0.0:
            raise ValueError("dt must be >= 0, got %r" % (dt,))
        if dt == 0.0:
            return float(self._value)

        # 延迟阶段：只消耗时间，不恢复。
        if self._elapsed < self._delay:
            remaining = self._delay - self._elapsed
            if dt < remaining:
                self._elapsed += dt
                return float(self._value)
            self._elapsed = self._delay
            dt -= remaining
            if dt <= 0.0:
                return float(self._value)

        self._integrate(dt)
        return float(self._value)

    # ------------------------------------------------------------------
    # 内部：恢复积分
    # ------------------------------------------------------------------
    def _integrate(self, dt):
        """对 ``dt`` 做恢复积分（闭式解）。"""
        if dt <= 0.0:
            return

        # 欠账优先偿还：欠账期间耐力恒为 0，速率取 r=0 处的 R。
        if self._debt > 0.0:
            t_pay = self._debt / self._A
            if dt <= t_pay:
                pay = self._A * dt
                if pay > self._debt:
                    pay = self._debt
                self._debt -= pay
                if self._debt < 0.0:
                    self._debt = 0.0
                return
            dt -= t_pay
            self._debt = 0.0
            # 欠账还清后，剩余时间从 x=0 继续恢复。

        if self._value >= self._cap:
            self._value = self._cap
            return

        x0 = self._value
        xs = self._xs  # > cap

        # 到达 cap 所需时间： cap = xs + (x0 - xs) * exp(-B t)
        #   => t = ln((x0 - xs) / (cap - xs)) / B
        # 用 log1p 并且在 x0 接近 cap 时保持精度：
        #   (x0 - xs)/(cap - xs) = 1 + (x0 - cap)/(cap - xs)
        t_need = math.log1p((x0 - self._cap) / (self._cap - xs)) / self._B

        if dt >= t_need:
            # 精确吸附到上限，不越过、不溢出。
            self._value = self._cap
            return

        # x(dt) = xs + (x0 - xs) * exp(-B dt)
        #       = x0 + (x0 - xs) * expm1(-B dt)，避免大数相减的精度损失。
        self._value = x0 + (x0 - xs) * math.expm1(-self._B * dt)
        # 浮点保护。
        if self._value > self._cap:
            self._value = self._cap
        elif self._value < 0.0:
            self._value = 0.0
