"""staminadrain 核心 API（初始未实现，仅标准库）。"""


class StaminaDrain:
    def __init__(self, cap, regen, delay):
        """构造"""
        raise NotImplementedError

    def drain(self, amount):
        """消耗"""
        raise NotImplementedError

    def tick(self, dt):
        """推进"""
        raise NotImplementedError

    def value(self):
        """当前值"""
        raise NotImplementedError
