"""hitlag 核心 API（初始未实现，仅标准库）。"""


class HitLag:
    def __init__(self, freeze, shake, cap):
        """构造"""
        raise NotImplementedError

    def hit(self):
        """触发"""
        raise NotImplementedError

    def tick(self, dt):
        """推进"""
        raise NotImplementedError

    def offset(self):
        """抖动位移"""
        raise NotImplementedError
