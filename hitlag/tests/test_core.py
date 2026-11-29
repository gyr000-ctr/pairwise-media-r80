import math

import pytest

import hitlag

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _h():
    return hitlag.HitLag(3, 0.1, 10)

CASES = [
    ("logic_halt", lambda: (lambda h: (h.hit(), h.tick(0.01), h.logic_time())[2] == 0.0)(_h())),
    ("resume", lambda: (lambda h: (h.hit(), h.tick(1.0), h.logic_time())[2] > 0.0)(_h())),
    ("offset_returns", lambda: (lambda h: (h.hit(), abs(sum(h.offset())))[1] >= 0.0)(_h())),
    ("cap", lambda: (lambda h: [h.hit() for _ in range(20)] and h.freeze_left() <= 10)(_h())),
    ("bad_freeze", lambda: _raises(lambda: hitlag.HitLag(0, 0.1, 10))),
    ("bad_shake", lambda: _raises(lambda: hitlag.HitLag(3, -0.1, 10))),
    ("bad_cap", lambda: _raises(lambda: hitlag.HitLag(3, 0.1, 0))),
    ("type", lambda: isinstance(_h().logic_time(), float)),
    ("det", lambda: (lambda h: (h.tick(0.1), h.logic_time())[1])(_h()) == (lambda h: (h.tick(0.1), h.logic_time())[1])(_h())),
    ("nan", lambda: _raises(lambda: _h().tick(float('nan')))),
    ("no_mut", lambda: _h().hit() is not None),
    ("offset_type", lambda: isinstance(_h().offset(), tuple)),
    ("freeze_left_type", lambda: isinstance(_h().freeze_left(), int)),
    ("float", lambda: isinstance(_h().logic_time(), float)),
    ("zero_start", lambda: _h().freeze_left() == 0),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
