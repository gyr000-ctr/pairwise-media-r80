import math

import pytest

import parrywindow

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _p():
    return parrywindow.ParryWindow(4, 12, 0.1)

CASES = [
    ("perfect", lambda: (lambda p: (p.parry(10), p.damage(10, 100.0))[1] == 0.0)(_p())),
    ("normal", lambda: (lambda p: (p.parry(10), p.damage(14, 100.0))[1] < 100.0)(_p())),
    ("outside", lambda: (lambda p: (p.parry(10), p.damage(30, 100.0))[1] == 100.0)(_p())),
    ("nested", lambda: _p().inside(10, 10) is True),
    ("bad_perfect", lambda: _raises(lambda: parrywindow.ParryWindow(0, 12, 0.1))),
    ("bad_normal", lambda: _raises(lambda: parrywindow.ParryWindow(4, 2, 0.1))),
    ("bad_penalty", lambda: _raises(lambda: parrywindow.ParryWindow(4, 12, 1.5))),
    ("type", lambda: isinstance(_p().damage(0, 100.0), float)),
    ("det", lambda: (lambda p: (p.parry(10), p.damage(14, 100.0))[1])(_p()) == (lambda p: (p.parry(10), p.damage(14, 100.0))[1])(_p())),
    ("no_mut", lambda: _p().parry(1) is not None),
    ("bool_type", lambda: isinstance(_p().inside(5, 5), bool)),
    ("nan", lambda: _raises(lambda: _p().damage(float('nan'), 100.0))),
    ("penalty", lambda: isinstance(_p().penalty_mult(3), float)),
    ("range", lambda: 0.0 <= _p().damage(14, 100.0) <= 100.0),
    ("frames", lambda: _p().perfect_frames() == 4),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
