"""dodgewindow 核心 API（初始未实现，仅标准库）。"""


class DodgeWindow:
    def __init__(self, iframes, cooldown, buffer):
        """构造"""
        raise NotImplementedError

    def dodge(self, frame):
        """闪避"""
        raise NotImplementedError

    def invulnerable(self, frame):
        """是否无敌"""
        raise NotImplementedError
