"""parrywindow 核心 API（仅标准库）。

模型
----
一次格挡发生在 ``parry(frame)``。以该帧为起点，存在两个 **半开区间**：

* 完美窗口 ``[f, f + perfect)``
* 普通窗口 ``[f, f + normal)``

约束 ``0 < perfect < normal`` 保证完美窗口真嵌套于普通窗口内；两者共享
起点，完美窗口占据普通窗口的前 ``perfect`` 帧，剩余部分 ``[f+perfect,
f+normal)`` 与完美窗口不相交（区间代数上嵌套且不重叠）。

命中判定（``damage``）：

* 偏移 ``off = hit - f``。
* ``0 <= off < perfect``  -> 完美格挡，伤害乘子恒为 0（精确 0.0）。
* ``perfect <= off < normal`` -> 普通格挡，伤害为
  ``raw * BLOCK_FACTOR * penalty_mult(streak)``，并截断到 ``[0, raw]``。
* 其它（含 ``off < 0`` 或 ``off >= normal``）-> 全额 ``raw``。

连续格挡惩罚 ``penalty_mult(streak) = 1 + penalty * (streak - 1)``，
关于 ``streak`` 单调不减（``penalty == 0`` 时恒为 1）。``streak`` 在新一次
格挡仍落在上一次的普通窗口内时递增，否则重置为 1。

全部接口只依赖 Python 标准库，判定路径为 O(1)，10 万次判定远低于 300 ms。
"""

import math

__all__ = [
    "ParryWindow",
    "ParryWindowError",
    "InvalidPerfectWindow",
    "InvalidNormalWindow",
    "InvalidPenalty",
    "InvalidFrame",
    "InvalidDamage",
    "InvalidWindowNesting",
    "is_nested",
    "is_disjoint",
]

# 普通格挡保留的伤害比例（完美格挡为 0，普通格挡为半数伤害）。
BLOCK_FACTOR = 0.5


class ParryWindowError(ValueError):
    """所有参数/判定错误的基类（仍属于 ``ValueError``）。"""


class InvalidPerfectWindow(ParryWindowError):
    """完美窗口帧数非法。"""


class InvalidNormalWindow(ParryWindowError):
    """普通窗口帧数非法（必须严格大于完美窗口）。"""


class InvalidPenalty(ParryWindowError):
    """连续格挡惩罚系数非法。"""


class InvalidFrame(ParryWindowError):
    """帧号非法（非数值或非有限值，例如 NaN/Inf）。"""


class InvalidDamage(ParryWindowError):
    """伤害数值非法（非数值或非有限值）。"""


class InvalidWindowNesting(ParryWindowError):
    """两个窗口区间不满足“嵌套且不重叠”的区间代数关系。"""


def is_nested(inner, outer):
    """半开区间 ``inner`` 是否嵌套于 ``outer`` 内（允许共享端点）。"""
    return outer[0] <= inner[0] and inner[1] <= outer[1]


def is_disjoint(a, b):
    """两个半开区间是否无交集。区间为空（start >= end）时视为不相交。"""
    if a[0] >= a[1] or b[0] >= b[1]:
        return True
    return a[1] <= b[0] or b[1] <= a[0]



def _as_int(value, exc, what):
    """校验 ``value`` 为正整数（接受整值 float）并返回 int。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise exc("%s must be a positive integer, got %r" % (what, value))
    if isinstance(value, float):
        if not math.isfinite(value) or value != int(value):
            raise exc("%s must be a positive integer, got %r" % (what, value))
        value = int(value)
    if value <= 0:
        raise exc("%s must be a positive integer, got %r" % (what, value))
    return value


def _as_frame(value, exc=InvalidFrame):
    """校验帧号：有限的 int/float，拒绝 bool、NaN 与 Inf。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise exc("frame must be a finite number, got %r" % (value,))
    if not math.isfinite(value):
        raise exc("frame must be finite, got %r" % (value,))
    return value


def _as_raw(value, exc=InvalidDamage):
    """校验伤害数值：有限的 int/float，拒绝 bool、NaN 与 Inf。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise exc("raw damage must be a finite number, got %r" % (value,))
    if not math.isfinite(value):
        raise exc("raw damage must be finite, got %r" % (value,))
    return value


class ParryWindow:
    """完美格挡 + 普通格挡的窗口模型。"""

    def __init__(self, perfect, normal, penalty):
        """构造。

        :param perfect: 完美窗口帧数，正整数。
        :param normal: 普通窗口总帧数，正整数且严格大于 ``perfect``。
        :param penalty: 连续格挡叠加惩罚系数，``0 <= penalty < 1``。
        :raises InvalidPerfectWindow: ``perfect`` 非正整数。
        :raises InvalidNormalWindow: ``normal`` 非正整数或未严格大于 ``perfect``。
        :raises InvalidPenalty: ``penalty`` 非有限数值或不在 ``[0, 1)``。
        """
        perfect = _as_int(perfect, InvalidPerfectWindow, "perfect frames")
        normal = _as_int(normal, InvalidNormalWindow, "normal frames")

        # 区间代数校验：完美窗口须真嵌套于普通窗口内，且两者共享起点时
        # 嵌套关系与“非完美部分不与完美部分相交”同时成立。
        perfect_iv = (0, perfect)
        normal_iv = (0, normal)
        if not is_nested(perfect_iv, normal_iv) or perfect >= normal:
            raise InvalidNormalWindow(
                "normal frames (%d) must be strictly greater than perfect "
                "frames (%d) so the perfect window nests inside the normal "
                "window" % (normal, perfect)
            )
        if not is_disjoint((perfect, normal), perfect_iv):
            raise InvalidWindowNesting(
                "perfect window %r must not overlap the remaining normal "
                "window %r" % (perfect_iv, (perfect, normal))
            )
        if isinstance(penalty, bool) or not isinstance(penalty, (int, float)):
            raise InvalidPenalty(
                "penalty must be a finite number in [0, 1), got %r"
                % (penalty,)
            )
        if not math.isfinite(penalty) or not (0.0 <= float(penalty) < 1.0):
            raise InvalidPenalty(
                "penalty must be a finite number in [0, 1), got %r"
                % (penalty,)
            )

        self._perfect = perfect
        self._normal = normal
        self._penalty = float(penalty)

        # 当前生效的格挡（None 表示尚未格挡）与连续格挡次数。
        self._parry_frame = None
        self._streak = 0

    # ------------------------------------------------------------------ 属性
    @property
    def perfect(self):
        """完美窗口帧数。"""
        return self._perfect

    @property
    def normal(self):
        """普通窗口总帧数。"""
        return self._normal

    @property
    def penalty(self):
        """连续格挡叠加惩罚系数。"""
        return self._penalty

    @property
    def streak(self):
        """当前连续格挡次数（未格挡时为 0）。"""
        return self._streak

    def perfect_frames(self):
        """返回完美窗口帧数（int）。"""
        return self._perfect

    def normal_frames(self):
        """返回普通窗口总帧数（int）。"""
        return self._normal

    # ------------------------------------------------------------------ 判定
    def inside(self, parry_frame, hit_frame):
        """判定 ``hit_frame`` 是否落在以 ``parry_frame`` 为起点的普通窗口内。

        使用半开区间 ``[parry_frame, parry_frame + normal)``，返回 bool。
        """
        p = _as_frame(parry_frame)
        h = _as_frame(hit_frame)
        return bool(0 <= (h - p) < self._normal)

    def is_perfect(self, parry_frame, hit_frame):
        """判定 ``hit_frame`` 是否落在以 ``parry_frame`` 为起点的完美窗口内。"""
        p = _as_frame(parry_frame)
        h = _as_frame(hit_frame)
        return bool(0 <= (h - p) < self._perfect)

    def penalty_mult(self, streak):
        """连续格挡惩罚乘子，关于 ``streak`` 单调不减。

        ``streak <= 1`` 时返回 ``1.0``；否则返回
        ``1 + penalty * (streak - 1)``。
        """
        if isinstance(streak, bool) or not isinstance(streak, int):
            raise InvalidPenalty(
                "streak must be an integer, got %r" % (streak,)
            )
        if streak <= 1:
            return 1.0
        return float(1.0 + self._penalty * (streak - 1))

    def windows(self, parry_frame=None):
        """返回 ``(perfect_interval, normal_interval)`` 两个半开区间。

        未提供 ``parry_frame`` 时使用当前生效的格挡；若从未格挡则返回
        ``(None, None)``。区间以 ``(start, end)`` 元组表示，可直接做嵌套
        / 不重叠的区间代数校验。
        """
        if parry_frame is None:
            f = self._parry_frame
            if f is None:
                return (None, None)
        else:
            f = _as_frame(parry_frame)
        return ((f, f + self._perfect), (f, f + self._normal))

    # ------------------------------------------------------------------ 行为
    def parry(self, frame):
        """在 ``frame`` 处格挡并返回 ``True``。

        若本次格挡仍落在上一次格挡的普通窗口内（连续格挡），则叠加惩罚；
        否则连续次数重置为 1。完美窗口始终以本次格挡帧为起点。
        """
        f = _as_frame(frame)
        if self._parry_frame is not None and 0 <= (f - self._parry_frame) < self._normal:
            self._streak += 1
        else:
            self._streak = 1
        self._parry_frame = f
        return True

    def damage(self, frame, raw):
        """结算 ``frame`` 处、原始伤害 ``raw`` 的最终伤害（float）。"""
        f = _as_frame(frame)
        r = _as_raw(raw)

        if self._parry_frame is None:
            return float(r)

        off = f - self._parry_frame
        if off < 0:
            return float(r)
        if off < self._perfect:
            # 完美格挡：伤害乘子恒为 0（精确 0.0，满足 <= 1e-12）。
            return 0.0
        if off < self._normal:
            value = r * (BLOCK_FACTOR * self.penalty_mult(self._streak))
            if value < 0.0:
                value = 0.0
            elif value > r:
                value = float(r)
            return float(value)
        return float(r)
