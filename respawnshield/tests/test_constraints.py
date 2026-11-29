"""题面全约束测试：分通道吸收、守恒、无敌帧优先级、一次性破盾、性能等。"""

import pytest

import respawnshield
from respawnshield import (
    DEFAULT_CHANNEL,
    InvalidCapacityError,
    InvalidDamageError,
    InvalidDurationError,
    InvalidSpeedError,
    InvalidTimeStepError,
    RespawnShield,
    STATE_BROKEN,
    STATE_CANCELLED,
    STATE_EXPIRED,
)


# --------------------------------------------------------------------- #
# 逻辑时间：与解析式一致 ≤1e-9
# --------------------------------------------------------------------- #
def test_logical_time_matches_analytic_formula():
    s = RespawnShield(5.0, 100.0, 1.0)
    dt = 0.01
    for i in range(1, 300):
        s.tick(dt)
        analytic = max(0.0, 5.0 - i * dt)
        assert abs(s.time_remaining() - analytic) <= 1e-9
        assert abs(s.elapsed() - i * dt) <= 1e-12


def test_fractional_ticks_expire_exactly():
    s = RespawnShield(1.0, 10.0, 1.0)
    for _ in range(10):
        s.tick(0.1)
    assert s.active() is False
    assert s.state() == STATE_EXPIRED
    assert s.time_remaining() == 0.0


def test_tick_returns_self_and_does_not_reset():
    s = RespawnShield(3.0, 50.0, 0.8)
    assert s.tick(0.5) is s
    assert abs(s.elapsed() - 0.5) <= 1e-12


# --------------------------------------------------------------------- #
# 分通道吸收
# --------------------------------------------------------------------- #
def test_channels_are_independent():
    s = RespawnShield(10.0, {"fire": 30.0, "ice": 20.0}, 1.0)
    assert s.absorb(30.0, "fire") == 30.0  # fire 被清空 -> 破盾
    assert s.broken() is True
    # ice 通道未受攻击，余量仍完整记录（破盾后随终态计入 lost，而非被吸收）
    assert s.absorbed("ice") == 0.0
    assert s.remaining("ice") == 0.0
    assert s.lost("ice") == 20.0


def test_partial_absorb_keeps_other_channels_intact():
    s = RespawnShield(10.0, {"fire": 30.0, "ice": 20.0}, 1.0)
    taken = s.absorb(12.0, "fire")
    assert taken == 12.0
    assert s.active() is True
    assert s.remaining("fire") == pytest.approx(18.0)
    assert s.remaining("ice") == 20.0
    assert s.remaining() == pytest.approx(38.0)


def test_absorb_never_overdraws_or_goes_negative():
    s = RespawnShield(10.0, {"fire": 25.0}, 1.0)
    taken = s.absorb(40.0, "fire")
    assert taken == 25.0
    assert s.remaining("fire") == 0.0
    assert s.broken() is True


def test_unknown_channel_absorbs_nothing():
    s = RespawnShield(10.0, {"fire": 25.0}, 1.0)
    assert s.absorb(10.0, "lightning") == 0.0
    assert s.active() is True
    assert s.remaining() == 25.0


def test_absorb_returns_float_and_damages_are_floats():
    s = RespawnShield(10.0, 50.0, 1.0)
    assert isinstance(s.absorb(10), float)
    assert isinstance(s.remaining(), float)


# --------------------------------------------------------------------- #
# 守恒：capacity == remaining + absorbed + lost，逐通道与总量 ≤1e-12
# --------------------------------------------------------------------- #
def _assert_conservation(s):
    for key, cap in s._capacity.items():
        identity = s.remaining(key) + s.absorbed(key) + s.lost(key)
        assert abs(identity - cap) <= 1e-12, key
    total_id = s.remaining() + s.absorbed() + s.lost()
    assert abs(total_id - s.capacity()) <= 1e-12


def test_conservation_through_mixed_absorbs():
    s = RespawnShield(20.0, {"a": 33.0, "b": 17.5, "c": 9.25}, 1.0)
    s.absorb(7.0, "a")
    s.absorb(17.5, "b")   # 恰好清空 b，但此时未破盾前的最后一击触发破盾
    # b 被清空 => 破盾；a、c 余量进入 lost
    assert s.broken() is True
    _assert_conservation(s)
    assert s.absorbed("b") == 17.5
    assert s.absorbed("a") == 7.0
    assert s.lost("a") == pytest.approx(26.0)
    assert s.lost("c") == pytest.approx(9.25)


def test_conservation_when_expired():
    s = RespawnShield(1.0, {"a": 30.0, "b": 20.0}, 1.0)
    s.absorb(10.0, "a")
    s.tick(2.0)
    assert s.state() == STATE_EXPIRED
    _assert_conservation(s)
    assert s.absorbed("a") == 10.0
    assert s.lost("a") == 20.0
    assert s.lost("b") == 20.0


def test_conservation_when_cancelled():
    s = RespawnShield(5.0, 40.0, 1.0)
    s.absorb(5.0)
    s.cancel()
    _assert_conservation(s)
    assert s.absorbed() == 5.0
    assert s.lost() == 35.0
    assert s.remaining() == 0.0


def test_conservation_many_tiny_updates():
    s = RespawnShield(1e6, 1000.0, 1.0)
    total = 0.0
    for i in range(200):
        d = 0.01 * (i % 7 + 1)
        total += s.absorb(min(d, s.remaining() or 0.0))
        if not s.active():
            break
    _assert_conservation(s)


# --------------------------------------------------------------------- #
# 无敌帧共存：取更强效果
# --------------------------------------------------------------------- #
def test_iframes_block_damage_without_consuming_shield():
    s = RespawnShield(10.0, 50.0, 1.0)
    s.grant_iframes(2.0)
    assert s.invincible() is True
    assert s.apply_damage(100.0, DEFAULT_CHANNEL) == 0.0
    assert s.remaining() == 50.0          # 护盾未被消耗
    assert s.active() is True


def test_shield_used_when_no_iframes():
    s = RespawnShield(10.0, 50.0, 1.0)
    assert s.invincible() is False
    assert s.apply_damage(30.0) == 0.0    # 护盾全额吸收
    assert s.remaining() == 20.0


def test_stronger_effect_selected_when_coexist():
    # 护盾只能吸收 10，攻击 40：仅护盾会漏过 30；无敌帧漏过 0 => 取无敌帧
    s = RespawnShield(10.0, 10.0, 1.0)
    s.grant_iframes(1.0)
    assert s.apply_damage(40.0) == 0.0
    assert s.remaining() == 10.0


def test_iframes_expire_on_logical_time():
    s = RespawnShield(10.0, 50.0, 1.0)
    s.grant_iframes(1.0)
    s.tick(0.9)
    assert s.invincible() is True
    s.tick(0.2)
    assert s.invincible() is False
    # 无敌帧结束后护盾正常生效
    assert s.apply_damage(20.0) == 0.0
    assert s.remaining() == 30.0


def test_iframes_independent_of_shield_lifecycle():
    s = RespawnShield(1.0, 50.0, 1.0)
    s.grant_iframes(5.0)
    s.tick(2.0)  # 护盾已超时
    assert s.active() is False
    assert s.invincible() is True
    assert s.apply_damage(999.0) == 0.0


# --------------------------------------------------------------------- #
# 一次性破盾
# --------------------------------------------------------------------- #
def test_break_event_fires_exactly_once():
    calls = []
    s = RespawnShield(5.0, 30.0, 1.0, on_break=lambda shield: calls.append(shield))
    s.absorb(30.0)          # 破盾
    s.absorb(30.0)          # 终态后不再触发
    s.tick(1.0)
    s.cancel()
    assert s.break_count() == 1
    assert len(calls) == 1
    assert calls[0] is s
    events = s.events()
    assert len(events) == 1
    assert events[0]["type"] == STATE_BROKEN


def test_break_is_terminal_and_records_channel():
    s = RespawnShield(10.0, {"fire": 10.0, "ice": 10.0}, 1.0)
    s.absorb(10.0, "fire")
    assert s.state() == STATE_BROKEN
    assert s.events()[0]["channel"] == "fire"
    # 终态后吸收为 0、时间不推进、无法取消回活
    assert s.absorb(5.0, "ice") == 0.0
    before = s.elapsed()
    s.tick(3.0)
    assert s.elapsed() == before
    s.cancel()
    assert s.state() == STATE_BROKEN


def test_no_break_on_partial_or_expire():
    s = RespawnShield(1.0, 30.0, 1.0)
    s.absorb(29.999)
    assert s.break_count() == 0
    s.tick(2.0)
    assert s.state() == STATE_EXPIRED
    assert s.break_count() == 0
    assert s.events() == ()


# --------------------------------------------------------------------- #
# 主动取消不可恢复
# --------------------------------------------------------------------- #
def test_cancel_is_irreversible():
    s = RespawnShield(5.0, 30.0, 1.0)
    s.cancel()
    assert s.active() is False
    assert s.state() == STATE_CANCELLED
    s.tick(1.0)
    assert s.state() == STATE_CANCELLED
    assert s.elapsed() == 0.0
    assert s.absorb(5.0) == 0.0
    # 重复取消保持同一终态
    s.cancel()
    assert s.state() == STATE_CANCELLED


# --------------------------------------------------------------------- #
# 性能：10 万次更新 ≤ 400ms
# --------------------------------------------------------------------- #
def test_100k_updates_under_budget():
    # 热循环放在独立模块，避免被 pytest assertion rewriting 改写。
    from tests._bench import run_100k_ticks

    elapsed, logical = run_100k_ticks()
    assert elapsed < 0.4, f"100k updates took {elapsed:.4f}s"
    # 10 万次更新后解析式仍精确
    assert abs(logical - 100_000 * 0.016) <= 1e-9


# --------------------------------------------------------------------- #
# 非法输入：可区分报错（各自独立异常类型，且都是 ValueError 子类）
# --------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "kwargs,exc",
    [
        (dict(duration=0.0), InvalidDurationError),
        (dict(duration=-1.0), InvalidDurationError),
        (dict(duration=float("nan")), InvalidDurationError),
        (dict(duration=float("inf")), InvalidDurationError),
        (dict(absorb=0.0), InvalidCapacityError),
        (dict(absorb=-5.0), InvalidCapacityError),
        (dict(absorb={}), InvalidCapacityError),
        (dict(absorb={"x": 0.0}), InvalidCapacityError),
        (dict(speed_mult=0.0), InvalidSpeedError),
        (dict(speed_mult=1.5), InvalidSpeedError),
        (dict(speed_mult=float("nan")), InvalidSpeedError),
    ],
)
def test_constructor_rejects_invalid_args(kwargs, exc):
    base = dict(duration=3.0, absorb=50.0, speed_mult=0.8)
    base.update(kwargs)
    with pytest.raises(exc):
        RespawnShield(**base)
    assert issubclass(exc, ValueError)


def test_tick_rejects_bad_step_with_distinct_error():
    s = RespawnShield(3.0, 50.0, 0.8)
    for bad in (float("nan"), float("inf"), -0.1):
        with pytest.raises(InvalidTimeStepError):
            s.tick(bad)


def test_absorb_rejects_bad_damage_with_distinct_error():
    s = RespawnShield(3.0, 50.0, 0.8)
    for bad in (float("nan"), float("inf"), -1.0):
        with pytest.raises(InvalidDamageError):
            s.absorb(bad)


def test_grant_iframes_rejects_bad_duration():
    s = RespawnShield(3.0, 50.0, 0.8)
    with pytest.raises(InvalidDurationError):
        s.grant_iframes(0.0)


# --------------------------------------------------------------------- #
# 杂项契约
# --------------------------------------------------------------------- #
def test_scalar_shield_uses_default_channel():
    s = RespawnShield(3.0, 50.0, 0.8)
    assert set(s._capacity) == {DEFAULT_CHANNEL}
    assert s.capacity() == 50.0


def test_active_is_python_bool():
    s = RespawnShield(3.0, 50.0, 0.8)
    assert isinstance(s.active(), bool)
    assert isinstance(s.invincible(), bool)


def test_deterministic_behaviour():
    def run():
        s = RespawnShield(5.0, {"a": 40.0, "b": 20.0}, 1.0)
        s.tick(0.37)
        s.absorb(12.0, "a")
        s.absorb(7.0, "b")
        return (s.remaining("a"), s.remaining("b"), s.time_remaining())

    first, second = run(), run()
    assert first == second
