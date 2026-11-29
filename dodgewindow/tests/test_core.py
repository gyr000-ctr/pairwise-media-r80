import math

import pytest

import dodgewindow

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _d():
    return dodgewindow.DodgeWindow(6, 20, 2)

CASES = [
    ("start", lambda: (lambda d: (d.dodge(10), d.invulnerable(10))[1] is True)(_d())),
    ("end", lambda: (lambda d: (d.dodge(10), d.invulnerable(16))[1] is False)(_d())),
    ("last", lambda: (lambda d: (d.dodge(10), d.invulnerable(15))[1] is True)(_d())),
    ("cooldown", lambda: (lambda d: (d.dodge(10), d.can_dodge(20))[1] is False)(_d())),
    ("ready", lambda: (lambda d: (d.dodge(10), d.can_dodge(30))[1] is True)(_d())),
    ("bad_iframes", lambda: _raises(lambda: dodgewindow.DodgeWindow(0, 20, 2))),
    ("bad_cooldown", lambda: _raises(lambda: dodgewindow.DodgeWindow(6, 0, 2))),
    ("bad_buffer", lambda: _raises(lambda: dodgewindow.DodgeWindow(6, 20, -1))),
    ("type", lambda: isinstance(_d().invulnerable(0), bool)),
    ("det", lambda: (lambda d: (d.dodge(10), d.invulnerable(11))[1])(_d()) == (lambda d: (d.dodge(10), d.invulnerable(11))[1])(_d())),
    ("no_mut", lambda: _d().dodge(1) is not None),
    ("bool_type", lambda: isinstance(_d().can_dodge(0), bool)),
    ("nan", lambda: _raises(lambda: _d().invulnerable(float('nan')))),
    ("buffered", lambda: isinstance(_d().buffered(1), bool)),
    ("frames", lambda: _d().iframes() == 6),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
