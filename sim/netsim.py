"""Netlist-level logic simulator for the 8bit_computer board.

Reads the KiCad netlist exported from the schematic (the same connectivity the PCB was
built and DRC-checked against) and simulates every chip behaviourally, pin by pin.
Nothing here knows how the CPU is "supposed" to be wired: a wrong pin on the board
shows up as wrong behaviour, a bus fight, or a stuck signal.

Logic levels: 1, 0, or None (undriven). TTL inputs read an undriven net as 1.
Resistors from a logic net to VCC/GND act as weak pulls; switches to VCC/GND drive hard.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import sexp  # noqa: E402

RAILS = {'VCC': 1, 'GND': 0}


class BusFight(Exception):
    pass


# ----------------------------------------------------------------------------- netlist
def load_netlist(path):
    n = sexp.parse(open(path, encoding='utf-8').read())

    def t(e, k):
        r = sexp.find(e, k)
        return r[0][1] if r and len(r[0]) > 1 else ''
    comps = {t(c, 'ref'): t(c, 'value') for c in sexp.find(sexp.find(n, 'components')[0], 'comp')}
    pins = {}
    for net in sexp.find(sexp.find(n, 'nets')[0], 'net'):
        name = t(net, 'name')
        for node in sexp.find(net, 'node'):
            pins.setdefault(t(node, 'ref'), {})[t(node, 'pin')] = name
    return comps, pins


def short(net):
    return net.split('/')[-1] if net else net


# ------------------------------------------------------------------------------ models
class Part:
    seq = False

    def __init__(self, sim, ref, value):
        self.sim, self.ref, self.value = sim, ref, value
        self.pins = sim.pins.get(ref, {})

    def net(self, p):
        return self.pins.get(str(p))

    def r(self, p):
        """TTL input read: undriven / unconnected reads as 1."""
        v = self.sim.val.get(self.net(p))
        return 1 if v is None else v

    def drive(self):
        return []

    def out(self, p, v):
        n = self.net(p)
        return [(n, v)] if n and v is not None else []


class Gates(Part):
    TABLE = {
        '74LS00': ([((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)], lambda a, b: 1 - (a & b)),
        '74LS02': ([((2, 3), 1), ((5, 6), 4), ((8, 9), 10), ((11, 12), 13)], lambda a, b: 1 - (a | b)),
        '74LS08': ([((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)], lambda a, b: a & b),
        '74LS32': ([((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)], lambda a, b: a | b),
        '74LS86': ([((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)], lambda a, b: a ^ b),
        '74LS04': ([((1,), 2), ((3,), 4), ((5,), 6), ((9,), 8), ((11,), 10), ((13,), 12)], lambda a: 1 - a),
    }

    def drive(self):
        gates, f = self.TABLE[self.value]
        o = []
        for ins, q in gates:
            o += self.out(q, f(*[self.r(i) for i in ins]))
        return o


class Reg173(Part):
    seq = True
    D, Q = (14, 13, 12, 11), (3, 4, 5, 6)

    def __init__(self, *a):
        super().__init__(*a)
        self.q = [0] * 4

    def clk(self):
        return self.r(7)

    def latch(self, s):
        if s[15] == 0 and s[9] == 0 and s[10] == 0:
            self.q = [s[d] for d in self.D]

    def snapshot(self):
        return {p: self.r(p) for p in self.D + (9, 10, 15)}

    def asynch(self):
        if self.r(15):
            self.q = [0] * 4

    def drive(self):
        if self.r(1) == 0 and self.r(2) == 0:
            return sum((self.out(p, v) for p, v in zip(self.Q, self.q)), [])
        return []


class Xcvr245(Part):
    A, B = (2, 3, 4, 5, 6, 7, 8, 9), (18, 17, 16, 15, 14, 13, 12, 11)

    def drive(self):
        if self.r(19):
            return []
        src, dst = (self.A, self.B) if self.r(1) else (self.B, self.A)
        o = []
        for s, d in zip(src, dst):
            o += self.out(d, self.r(s))
        return o


class Add283(Part):
    A, B, S = (5, 3, 14, 12), (6, 2, 15, 11), (4, 1, 13, 10)

    def drive(self):
        a = sum(self.r(p) << i for i, p in enumerate(self.A))
        b = sum(self.r(p) << i for i, p in enumerate(self.B))
        s = a + b + self.r(7)
        o = [x for i, p in enumerate(self.S) for x in self.out(p, (s >> i) & 1)]
        return o + self.out(9, (s >> 4) & 1)


class Cnt161(Part):
    seq = True
    D, Q = (3, 4, 5, 6), (14, 13, 12, 11)

    def __init__(self, *a):
        super().__init__(*a)
        self.q = 0

    def clk(self):
        return self.r(2)

    def snapshot(self):
        return {p: self.r(p) for p in self.D + (1, 7, 9, 10)}

    def latch(self, s):
        if s[1] == 0:
            return
        if s[9] == 0:
            self.q = sum(s[p] << i for i, p in enumerate(self.D))
        elif s[7] and s[10]:
            self.q = (self.q + 1) & 15

    def asynch(self):
        if self.r(1) == 0:
            self.q = 0

    def drive(self):
        o = [x for i, p in enumerate(self.Q) for x in self.out(p, (self.q >> i) & 1)]
        return o + self.out(15, int(self.q == 15 and self.r(10)))


class Mux157(Part):
    SEC = ((2, 3, 4), (5, 6, 7), (11, 10, 9), (14, 13, 12))

    def drive(self):
        o = []
        for i0, i1, z in self.SEC:
            v = 0 if self.r(15) else (self.r(i1) if self.r(1) else self.r(i0))
            o += self.out(z, v)
        return o


class Ram189(Part):
    A, D, Q = (1, 15, 14, 13), (4, 6, 10, 12), (5, 7, 9, 11)

    def __init__(self, *a):
        super().__init__(*a)
        self.mem = [0] * 16

    def addr(self):
        return sum(self.r(p) << i for i, p in enumerate(self.A))

    def asynch(self):       # level-sensitive write while /CS and /WE are low
        if self.r(2) == 0 and self.r(3) == 0:
            self.mem[self.addr()] = sum(self.r(p) << i for i, p in enumerate(self.D))

    def drive(self):
        if self.r(2) == 0 and self.r(3) == 1:
            w = self.mem[self.addr()]
            return [x for i, p in enumerate(self.Q) for x in self.out(p, 1 - ((w >> i) & 1))]
        return []


class Reg273(Part):
    seq = True
    D, Q = (3, 4, 7, 8, 13, 14, 17, 18), (2, 5, 6, 9, 12, 15, 16, 19)

    def __init__(self, *a):
        super().__init__(*a)
        self.q = 0

    def clk(self):
        return self.r(11)

    def snapshot(self):
        return {p: self.r(p) for p in self.D + (1,)}

    def latch(self, s):
        if s[1]:
            self.q = sum(s[p] << i for i, p in enumerate(self.D))

    def asynch(self):
        if self.r(1) == 0:
            self.q = 0

    def drive(self):
        return [x for i, p in enumerate(self.Q) for x in self.out(p, (self.q >> i) & 1)]


class Dec138(Part):
    O = (15, 14, 13, 12, 11, 10, 9, 7)

    def drive(self):
        en = self.r(4) == 0 and self.r(5) == 0 and self.r(6) == 1
        a = self.r(1) | self.r(2) << 1 | self.r(3) << 2
        return [x for i, p in enumerate(self.O) for x in self.out(p, 0 if en and i == a else 1)]


class Dec139(Part):
    SEC = ((1, 2, 3, (4, 5, 6, 7)), (15, 14, 13, (12, 11, 10, 9)))

    def drive(self):
        o = []
        for e, a0, a1, outs in self.SEC:
            a = self.r(a0) | self.r(a1) << 1
            o += [x for i, p in enumerate(outs) for x in self.out(p, 0 if self.r(e) == 0 and i == a else 1)]
        return o


class JK76(Part):
    """Dual JK flip-flop, negative-edge triggered (as used: J=K=1 toggle counter)."""
    seq = True
    FF = ((1, 2, 3, 4, 16, 15, 14), (6, 7, 8, 9, 12, 11, 10))  # clk pr clr j k q nq

    def __init__(self, *a):
        super().__init__(*a)
        self.q = [0, 0]
        self.prev = [1, 1]

    def edges(self):
        hit = []
        for i, f in enumerate(self.FF):
            c = self.r(f[0])
            if self.prev[i] == 1 and c == 0:
                hit.append(i)
        return hit

    def snapshot(self):
        return {i: (self.r(f[3]), self.r(f[4])) for i, f in enumerate(self.FF)}

    def latch_ff(self, i, s):
        j, k = s[i]
        if j and k:
            self.q[i] ^= 1
        elif j:
            self.q[i] = 1
        elif k:
            self.q[i] = 0

    def asynch(self):
        for i, f in enumerate(self.FF):
            if self.r(f[1]) == 0:
                self.q[i] = 1
            if self.r(f[2]) == 0:
                self.q[i] = 0

    def drive(self):
        o = []
        for i, f in enumerate(self.FF):
            o += self.out(f[5], self.q[i]) + self.out(f[6], 1 - self.q[i])
        return o


class Rom28C16(Part):
    A = (8, 7, 6, 5, 4, 3, 2, 1, 23, 22, 19)
    D = (9, 10, 11, 13, 14, 15, 16, 17)

    def __init__(self, *a):
        super().__init__(*a)
        self.image = bytes(2048)

    def drive(self):
        if self.r(18) == 0 and self.r(20) == 0 and self.r(21) == 1:
            a = sum(self.r(p) << i for i, p in enumerate(self.A))
            w = self.image[a]
            return [x for i, p in enumerate(self.D) for x in self.out(p, (w >> i) & 1)]
        return []


class Timer555(Part):
    """Behaviour derived from how the 555 is wired on the board:
    astable (TRIG=THR, separate DIS)  -> oscillator stepped by the testbench
    monostable (THR=DIS, TRIG separate) -> output high while TRIG is held low
    bistable (THR tied to GND)          -> TRIG low sets, /RESET low clears."""

    def __init__(self, *a):
        super().__init__(*a)
        n = self.net
        if n(6) == 'GND':
            self.mode = 'bistable'
        elif n(2) == n(6):
            self.mode = 'astable'
        elif n(6) == n(7):
            self.mode = 'monostable'
        else:
            self.mode = 'unknown'
        self.q = 0

    def asynch(self):
        if self.mode == 'bistable':
            if self.r(4) == 0:
                self.q = 0
            elif self.r(2) == 0:
                self.q = 1
        elif self.mode == 'monostable':
            self.q = int(self.r(2) == 0)

    def drive(self):
        return self.out(3, self.q)


class EdgeCap(Part):
    """C7 + R58: differentiates the rising CLK edge into a short high pulse."""
    seq = True

    def __init__(self, sim, ref, value, src, dst):
        super().__init__(sim, ref, value)
        self.src, self.dst, self.pulse = src, dst, False

    def drive(self):
        return [(self.dst, 1)] if self.pulse else []


class Switch(Part):
    def __init__(self, sim, ref, value, kind):
        super().__init__(sim, ref, value)
        self.kind = kind
        self.closed = set()       # set of (pin_a, pin_b)

    def drive(self):
        o = []
        for a, b in self.closed:
            na, nb = self.net(a), self.net(b)
            if na in RAILS and nb and nb not in RAILS:
                o.append((nb, RAILS[na]))
            elif nb in RAILS and na and na not in RAILS:
                o.append((na, RAILS[nb]))
        return o

    # front-panel helpers
    def spdt(self, pos):          # pos 'A' -> common(2)-1, 'C' -> common(2)-3
        self.closed = {(2, 1)} if pos == 'A' else {(2, 3)}

    def push(self, down):
        self.closed = {(1, 2)} if down else set()

    def dip(self, on_mask, n):    # bit k of on_mask -> switch k+1 closed
        span = 2 * n + 1
        self.closed = {(k + 1, span - (k + 1)) for k in range(n) if on_mask >> k & 1}


MODELS = {'74LS173': Reg173, '74LS245': Xcvr245, '74LS283': Add283, '74LS161': Cnt161,
          '74LS157': Mux157, '74LS189': Ram189, '74LS273': Reg273, '74LS138': Dec138,
          '74LS139': Dec139, '74LS76': JK76, '28C16': Rom28C16, 'LM555': Timer555}


# ------------------------------------------------------------------------------ engine
class Sim:
    def __init__(self, netlist):
        self.comps, self.pins = load_netlist(netlist)
        self.val = {}
        self.parts = {}
        self.fights = []
        self.weak = {}
        for ref, value in self.comps.items():
            if value in Gates.TABLE:
                self.parts[ref] = Gates(self, ref, value)
            elif value in MODELS:
                self.parts[ref] = MODELS[value](self, ref, value)
            elif ref.startswith('SW'):
                self.parts[ref] = Switch(self, ref, value, ref)
        # resistors: weak pull when one end is a rail and the other a logic net
        logic_nets = {n for ref, p in self.pins.items() if ref.startswith('U') for n in p.values()}
        for ref, p in self.pins.items():
            if ref.startswith('R') and not ref.startswith('RV'):
                a, b = p.get('1'), p.get('2')
                for x, y in ((a, b), (b, a)):
                    if x in RAILS and y in logic_nets:
                        self.weak[y] = RAILS[x]
        # capacitors between two logic nets with a pull-down on one side -> edge detector
        for ref, p in self.pins.items():
            if ref.startswith('C'):
                a, b = p.get('1'), p.get('2')
                if a in logic_nets and b in logic_nets and a not in RAILS and b not in RAILS:
                    src, dst = (a, b) if self.weak.get(b) == 0 else (b, a)
                    self.parts[ref] = EdgeCap(self, ref, 'C', src, dst)
        self.osc = {r: p for r, p in self.parts.items() if isinstance(p, Timer555) and p.mode == 'astable'}
        self.prev_clk = {}
        self.saved = {}

    # -- combinational settle
    def settle(self, limit=200):
        for _ in range(limit):
            for p in self.parts.values():
                if hasattr(p, 'asynch'):
                    p.asynch()
            drivers = {}
            for p in self.parts.values():
                for n, v in p.drive():
                    drivers.setdefault(n, []).append((v, p.ref))
            new = dict(RAILS)
            fights = []
            for n, d in drivers.items():
                if n in RAILS:
                    continue
                vs = {v for v, _ in d}
                if len(vs) > 1:
                    fights.append((n, d))
                new[n] = d[0][0] if len(vs) == 1 else 0
            for n, w in self.weak.items():
                if n not in drivers:
                    new[n] = w
            if new == self.val:
                self.fights = fights
                return
            self.val = new
        raise RuntimeError('logic did not settle (oscillation)')

    def _clk_of(self, p):
        if isinstance(p, EdgeCap):
            return self.val.get(p.src, 0)
        return p.clk() if hasattr(p, 'clk') else None

    def save(self):
        for r, p in self.parts.items():
            if not p.seq:
                continue
            if isinstance(p, JK76):
                p.prev = [p.r(f[0]) for f in p.FF]
                self.saved[r] = p.snapshot()
            else:
                self.prev_clk[r] = self._clk_of(p)
                if hasattr(p, 'snapshot'):
                    self.saved[r] = p.snapshot()

    def update(self):
        """Settle, then fire every clock edge (data sampled before the edge) until quiet."""
        self.settle()
        for _ in range(50):
            fired = False
            for r, p in self.parts.items():
                if not p.seq:
                    continue
                if isinstance(p, JK76):
                    for i in p.edges():
                        p.latch_ff(i, self.saved[r])
                        fired = True
                    continue
                c, pc = self._clk_of(p), self.prev_clk.get(r)
                if pc == 0 and c == 1:
                    if isinstance(p, EdgeCap):
                        p.pulse = True
                    else:
                        p.latch(self.saved[r])
                    fired = True
            self.save()
            self.settle()
            if not fired:
                break
        # the RC pulse decays after the edge has propagated (RAM write happens during it)
        if any(isinstance(p, EdgeCap) and p.pulse for p in self.parts.values()):
            for p in self.parts.values():
                if isinstance(p, EdgeCap):
                    p.pulse = False
            self.settle()
            self.save()
        if self.fights:
            raise BusFight('; '.join('%s driven by %s' % (short(n), ', '.join('%s=%d' % (r, v) for v, r in d))
                                     for n, d in self.fights))

    # -- helpers
    def get(self, name):
        for n, v in self.val.items():
            if short(n) == name:
                return 1 if v is None else v
        raise KeyError(name)

    def word(self, prefix, bits):
        return sum(self.get('%s%d' % (prefix, i)) << i for i in range(bits))
