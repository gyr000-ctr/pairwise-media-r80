"""题面约束的补充回归测试（区间代数、解析式、惩罚单调、性能、报错可分）。"""

import math
import time

import pytest

import parrywindow
from parrywindow import (
    InvalidDamage,
    InvalidFrame,
    InvalidNormalWindow,
    InvalidPenalty,
    InvalidPerfectWindow,
    is_disjoint,
    is_nested,
)

P = 4
N = 12
PEN = 0.1


def _p():
    return parrywindow.ParryWindow(P, N, PEN)


def test_perfect_zero_multiplier():
    p = _p()
    p.parry(10)
    for off in range(P):
        assert abs(p.damage(10 + off, 100.0)) <= 1e-12
        assert p.damage(10 + off, 100.0) == 0.0


def test_normal_matches_analytic():
    p = _p()
    p.parry(10)
    for off in range(P, N):
        expected = 100.0 * 0.5 * p.penalty_mult(p.streak)
        assert abs(p.damage(10 + off, 100.0) - expected) <= 1e-12


def test_outside_full_damage():
    p = _p()
    p.parry(10)
    for hit in (-1, 9, 22, 23, 1000):
        assert p.damage(hit, 100.0) == 100.0


def test_windows_nested_and_disjoint():
    p = _p()
    perfect, normal = p.windows(10)
    assert perfect == (10, 10 + P)
    assert normal == (10, 10 + N)
    assert is_nested(perfect, normal)
    # 普通窗口去除完美部分后与完美窗口不相交
    assert is_disjoint((perfect[1], normal[1]), perfect)


@pytest.mark.parametrize("bad", [0, -1, 2.5, float("nan"), True, "4"])
def test_bad_perfect(bad):
    with pytest.raises(InvalidPerfectWindow):
        parrywindow.ParryWindow(bad, N, PEN)


@pytest.mark.parametrize("bad", [P, P - 1, 0, 2.5, None])
def test_bad_normal(bad):
    with pytest.raises(InvalidNormalWindow):
        parrywindow.ParryWindow(P, bad, PEN)


@pytest.mark.parametrize("bad", [-0.1, 1.0, 1.5, float("nan"), float("inf"), True, "x"])
def test_bad_penalty(bad):
    with pytest.raises(InvalidPenalty):
        parrywindow.ParryWindow(P, N, bad)


def test_errors_are_distinguishable():
    # 三者互不为对方的子类，可按类型区分。
    assert not issubclass(InvalidPerfectWindow, InvalidNormalWindow)
    assert not issubclass(InvalidNormalWindow, InvalidPenalty)
    assert not issubclass(InvalidPerfectWindow, InvalidPenalty)
    for exc in (InvalidPerfectWindow, InvalidNormalWindow, InvalidPenalty):
        assert issubclass(exc, parrywindow.ParryWindowError)
        assert issubclass(exc, ValueError)


def test_penalty_monotonic_non_decreasing():
    p = _p()
    vals = [p.penalty_mult(k) for k in range(0, 50)]
    assert vals[0] == 1.0 and vals[1] == 1.0
    assert all(b >= a for a, b in zip(vals, vals[1:]))
    assert abs(p.penalty_mult(3) - (1.0 + PEN * 2)) <= 1e-12


def test_streak_stacks_and_resets():
    p = _p()
    p.parry(0)
    assert p.streak == 1
    p.parry(11)
    assert p.streak == 2
    p.parry(22)
    assert p.streak == 3
    p.parry(100)  # 超出上一次窗口 -> 重置
    assert p.streak == 1


def test_deterministic_and_non_mutating_reads():
    def run():
        p = _p()
        p.parry(10)
        return p.damage(14, 100.0)

    assert run() == run()
    p = _p()
    p.parry(10)
    before = p.damage(14, 100.0)
    p.damage(30, 100.0)
    p.inside(10, 15)
    assert p.damage(14, 100.0) == before
    assert isinstance(p.damage(14, 100.0), float)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "1", None])
def test_bad_frame(bad):
    with pytest.raises(InvalidFrame):
        _p().damage(bad, 100.0)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "1", None])
def test_bad_raw(bad):
    with pytest.raises(InvalidDamage):
        _p().damage(0.0, bad)


def test_half_open_boundaries():
    p = _p()
    p.parry(10)
    assert p.inside(10, 10) is True
    assert p.inside(10, 10 + N - 1) is True
    assert p.inside(10, 10 + N) is False
    assert p.inside(10, 9) is False
    assert isinstance(p.inside(10, 10), bool)
    assert p.is_perfect(10, 10 + P - 1) is True
    assert p.is_perfect(10, 10 + P) is False


def test_100k_within_300ms():
    p = _p()
    p.parry(10)
    start = time.perf_counter()
    total = 0.0
    for i in range(100_000):
        total += p.damage(10 + (i % 20), 100.0)
    elapsed = time.perf_counter() - start
    assert elapsed < 0.3, "100k 判定耗时 %.3f s" % elapsed
    assert total >= 0.0
