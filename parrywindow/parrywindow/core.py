"""parrywindow 核心 API（初始未实现，仅标准库）。"""


class ParryWindow:
    def __init__(self, perfect, normal, penalty):
        """构造"""
        raise NotImplementedError

    def parry(self, frame):
        """格挡"""
        raise NotImplementedError

    def damage(self, frame, raw):
        """结算"""
        raise NotImplementedError
