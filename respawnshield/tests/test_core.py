import math

import pytest

import respawnshield

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _r():
    return respawnshield.RespawnShield(3.0, 50.0, 0.8)

CASES = [
    ("active", lambda: _r().active() is True),
    ("expire", lambda: (_r().tick(4.0), _r().active())[1] is False),
    ("absorb", lambda: (_r().absorb(20.0), _r().remaining())[1] == 30.0),
    ("break", lambda: (_r().absorb(60.0), _r().active())[1] is False),
    ("cancel", lambda: (_r().cancel(), _r().active())[1] is False),
    ("bad_duration", lambda: _raises(lambda: respawnshield.RespawnShield(0.0, 50.0, 0.8))),
    ("bad_absorb", lambda: _raises(lambda: respawnshield.RespawnShield(3.0, 0.0, 0.8))),
    ("bad_speed", lambda: _raises(lambda: respawnshield.RespawnShield(3.0, 50.0, 1.5))),
    ("type", lambda: isinstance(_r().absorb(10.0), float)),
    ("det", lambda: (lambda s: (s.absorb(10.0), s.remaining())[1])(_r()) == (lambda s: (s.absorb(10.0), s.remaining())[1])(_r())),
    ("no_mut", lambda: _r().tick(0.1) is not None),
    ("nan", lambda: _raises(lambda: _r().tick(float('nan')))),
    ("bool_type", lambda: isinstance(_r().active(), bool)),
    ("speed", lambda: _r().speed_mult() == 0.8),
    ("remaining_type", lambda: isinstance(_r().remaining(), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
