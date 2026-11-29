"""dodgewindow 核心 API（仅标准库）。

闪避窗口：无敌帧为半开区间 [start, start + iframes)，
冷却区间 [start, start + cooldown)，其中纯冷却段
[start + iframes, start + cooldown) 与无敌段无交集
（区间代数校验，构造时 cooldown < iframes 即报错）。
命中判定通过有序区间表做区间查询（bisect），
窗口内全部命中一律免疫。输入缓冲允许在冷却结束前
buffer 帧内按下闪避，精确对齐到冷却结束帧触发。
"""

import math
from bisect import bisect_right
from fractions import Fraction

__all__ = ["DodgeWindow"]


def _check_count(value, name):
    """构造参数校验：非法帧数按参数可区分报错。"""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            "%s 必须为 int, 得到 %s" % (name, type(value).__name__))
    return value


def _check_frame(frame, name="frame"):
    """帧号校验：NaN / 无穷 / 负数分别可区分报错。"""
    if isinstance(frame, bool) or not isinstance(frame, (int, float)):
        raise TypeError(
            "%s 必须为数值帧号, 得到 %s" % (name, type(frame).__name__))
    if isinstance(frame, float):
        if math.isnan(frame):
            raise ValueError("%s 不能为 NaN" % name)
        if math.isinf(frame):
            raise ValueError("%s 不能为无穷" % name)
    if frame < 0:
        raise ValueError("%s 不能为负: %r" % (name, frame))
    return frame


class DodgeWindow:
    def __init__(self, iframes, cooldown, buffer):
        """构造。iframes >= 1, cooldown >= iframes, buffer >= 0。"""
        _check_count(iframes, "iframes")
        _check_count(cooldown, "cooldown")
        _check_count(buffer, "buffer")
        if iframes < 1:
            raise ValueError("iframes 必须 >= 1, 得到 %r" % (iframes,))
        if cooldown < 1:
            raise ValueError("cooldown 必须 >= 1, 得到 %r" % (cooldown,))
        if buffer < 0:
            raise ValueError("buffer 必须 >= 0, 得到 %r" % (buffer,))
        # 区间代数校验：无敌段 [s, s+iframes) 与纯冷却段
        # [s+iframes, s+cooldown) 必须无交集，重叠即报错。
        if cooldown < iframes:
            raise ValueError(
                "cooldown(%r) 小于 iframes(%r): 无敌区间与冷却区间重叠"
                % (cooldown, iframes))
        self._iframes = iframes
        self._cooldown = cooldown
        self._buffer = buffer
        self._starts = []           # 各次闪避起始帧（单调递增）
        self._ends = []             # 对应无敌区间结束帧（半开，不含）
        self._cooldown_until = 0    # 当前冷却结束帧（半开，不含）
        self._buffered_trigger = None  # 已缓冲输入的触发帧

    # ---- 参数访问 ----
    def iframes(self):
        return self._iframes

    def cooldown(self):
        return self._cooldown

    def buffer(self):
        return self._buffer

    # ---- 判定 ----
    def can_dodge(self, frame):
        """该帧是否可闪避（冷却已结束）。"""
        _check_frame(frame)
        return frame >= self._cooldown_until

    def invulnerable(self, frame):
        """该帧是否无敌：对有序无敌区间表做区间查询（半开区间）。"""
        _check_frame(frame)
        i = bisect_right(self._starts, frame) - 1
        return i >= 0 and frame < self._ends[i]

    def buffered(self, frame):
        """该帧是否存在尚未触发的缓冲输入。"""
        _check_frame(frame)
        return (self._buffered_trigger is not None
                and frame < self._buffered_trigger)

    # ---- 行为 ----
    def _start(self, frame):
        # 区间代数校验：新无敌区间不得与既有区间相交。
        if self._starts and frame < self._ends[-1]:
            raise ValueError(
                "无敌区间重叠: [%r, %r) 与 [%r, %r)"
                % (self._starts[-1], self._ends[-1],
                   frame, frame + self._iframes))
        self._starts.append(frame)
        self._ends.append(frame + self._iframes)
        self._cooldown_until = frame + self._cooldown

    def dodge(self, frame):
        """闪避。冷却中且在缓冲窗口内则按帧精确对齐到冷却结束帧。

        返回无敌区间 (start, end)（半开）。冷却中且不在缓冲窗口内
        则报错（可与非法帧数区分）。
        """
        _check_frame(frame)
        if frame >= self._cooldown_until:
            self._start(frame)
            self._buffered_trigger = None
            return (frame, frame + self._iframes)
        if self._buffer > 0 and frame >= self._cooldown_until - self._buffer:
            trigger = self._cooldown_until  # 精确对齐到冷却结束帧
            self._start(trigger)
            self._buffered_trigger = trigger
            return (trigger, trigger + self._iframes)
        raise ValueError(
            "冷却中且不在缓冲窗口内: frame=%r, 冷却至 %r"
            % (frame, self._cooldown_until))

    # ---- 时间缩放 ----
    @staticmethod
    def remap_frame(frame, scale):
        """时间缩放的帧号重映射。

        用 Fraction 做精确有理数运算后再转 float，
        与未缩放结果一致（误差 <= 1e-12）。
        """
        _check_frame(frame)
        if isinstance(scale, bool) or not isinstance(scale, (int, float)):
            raise TypeError(
                "scale 必须为数值, 得到 %s" % type(scale).__name__)
        if isinstance(scale, float) and (math.isnan(scale) or math.isinf(scale)):
            raise ValueError("scale 不能为 NaN 或无穷")
        if scale <= 0:
            raise ValueError("scale 必须为正: %r" % (scale,))
        return float(Fraction(frame) * Fraction(scale))
