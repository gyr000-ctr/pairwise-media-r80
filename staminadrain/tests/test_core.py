import math

import pytest

import staminadrain

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _s():
    return staminadrain.StaminaDrain(100.0, 20.0, 1.0)

CASES = [
    ("full", lambda: _s().value() == 100.0),
    ("drain", lambda: (lambda s: (s.drain(30.0), s.value())[1])(_s()) == 70.0),
    ("delay", lambda: (lambda s: (s.drain(30.0), s.tick(0.5), s.value())[2])(_s()) == 70.0),
    ("regen", lambda: (lambda s: (s.drain(30.0), s.tick(2.0), s.value())[2])(_s()) > 70.0),
    ("cap", lambda: (lambda s: (s.tick(1000.0), s.value())[1])(_s()) == 100.0),
    ("bad_cap", lambda: _raises(lambda: staminadrain.StaminaDrain(0.0, 20.0, 1.0))),
    ("bad_regen", lambda: _raises(lambda: staminadrain.StaminaDrain(100.0, 0.0, 1.0))),
    ("bad_delay", lambda: _raises(lambda: staminadrain.StaminaDrain(100.0, 20.0, -1.0))),
    ("type", lambda: isinstance(_s().drain(1.0), float)),
    ("det", lambda: (lambda s: (s.drain(10.0), s.value())[1])(_s()) == (lambda s: (s.drain(10.0), s.value())[1])(_s())),
    ("no_mut", lambda: _s().tick(0.1) is not None),
    ("nan", lambda: _raises(lambda: _s().tick(float('nan')))),
    ("value_type", lambda: isinstance(_s().value(), float)),
    ("overdrain", lambda: _raises(lambda: _s().drain(200.0))),
    ("float", lambda: isinstance(_s().value(), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
