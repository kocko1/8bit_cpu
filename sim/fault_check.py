"""Sanity check of the simulator itself: inject wiring faults into the netlist and make sure
the test programs catch every one of them. A simulator that passes everything is only
useful if it fails when the board is wrong.

  python sim/fault_check.py
"""
import io
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_tests  # noqa: E402
from netsim import Sim  # noqa: E402


def swap(ref, a, b):
    def f(pins):
        p = pins[ref]
        p[str(a)], p[str(b)] = p[str(b)], p[str(a)]
    return f


def cut(ref, pin):
    def f(pins):
        pins[ref][str(pin)] = 'unconnected-fault-%s-%s' % (ref, pin)
    return f


def tie(ref, pin, net):
    def f(pins):
        pins[ref][str(pin)] = net
    return f


FAULTS = [
    ('A register U9: D0/D1 swapped', swap('U9', 14, 13)),
    ('B register U11 D3 open', cut('U11', 11)),
    ('ALU adder U21 carry-in open', cut('U21', 7)),
    ('ALU bus driver U17 /OE stuck low', tie('U17', 19, 'GND')),
    ('RAM U25 address A2/A3 swapped', swap('U25', 14, 13)),
    ('PC U35 count-enable CET open', tie('U35', 10, 'GND')),
    ('IR U14 load enable E1 open (floats high)', cut('U14', 9)),
    ('Microcode U47 HLT output open', cut('U47', 17)),
    ('Control inverter U49 /AI output open', cut('U49', 10)),
    ('Flags U19 ZERO input open', cut('U19', 13)),
    ('Output latch U44 Q0/Q1 swapped', swap('U44', 2, 5)),
    ('Step decoder U50 A2 open', cut('U50', 3)),
]


def run_with(fault):
    orig = Sim.__init__

    def patched(self, netlist):
        orig(self, netlist)
        fault(self.pins)
    Sim.__init__ = patched
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rc = run_tests.main()
    except Exception as e:      # oscillation, etc. also counts as detected
        rc = 'error: %s' % e
    finally:
        Sim.__init__ = orig
    return rc


def main():
    caught = 0
    for name, f in FAULTS:
        rc = run_with(f)
        hit = rc != 0
        caught += hit
        print('%-8s %s%s' % ('CAUGHT' if hit else 'MISSED', name, '' if isinstance(rc, int) else '  (%s)' % rc[:80]))
    print('\n%d / %d injected faults detected' % (caught, len(FAULTS)))
    return 0 if caught == len(FAULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
