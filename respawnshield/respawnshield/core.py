"""respawnshield 核心 API（初始未实现，仅标准库）。"""


class RespawnShield:
    def __init__(self, duration, absorb, speed_mult):
        """构造"""
        raise NotImplementedError

    def absorb(self, dmg):
        """吸收"""
        raise NotImplementedError

    def tick(self, dt):
        """推进"""
        raise NotImplementedError

    def active(self):
        """是否生效"""
        raise NotImplementedError
