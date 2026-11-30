"""Testbench: program the board through its own front panel, run, read the 7-segment display.

  python sim/run_tests.py

Every step uses only the board's real controls: SW6 RUN/PROG, SW5 address DIP, SW3 data DIP,
SW4 WRITE, SW8 RESET, SW2 AUTO/MANUAL, and the U1 clock oscillator. Results are read from the
four 7-segment displays (scanned via the U39 multiplex oscillator) and the output-register latch.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from netsim import Sim, BusFight  # noqa: E402
import roms  # noqa: E402

NETLIST = os.path.join(os.path.dirname(HERE), 'output', '8bit_computer.net')
if not os.path.exists(NETLIST):      # fresh clone: use the netlist committed next to the simulator
    NETLIST = os.path.join(HERE, '8bit_computer.net')
if os.environ.get('SIM_NETLIST'):     # e.g. sim/pcb_board.net to test the routed board itself
    NETLIST = os.environ['SIM_NETLIST']

# which ROM goes in which socket (identified from the board: A7 tie selects the control byte)
SEG_ORDER = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'DP']


class Board:
    def __init__(self):
        self.s = Sim(NETLIST)
        p = self.s.parts
        mc = roms.microcode()
        for ref in ('U47', 'U52'):
            p[ref].image = mc
        p['U45'].image = roms.display()
        self.sw = {r: p[r] for r in ('SW2', 'SW3', 'SW4', 'SW5', 'SW6', 'SW7', 'SW8', 'SW1')}
        self.sw['SW2'].spdt('A')          # AUTO clock
        self.sw['SW6'].spdt('C')          # RUN
        self.sw['SW7'].closed = set()     # unsigned display
        self.clk = p['U1']
        self.mux = p['U39']
        self.s.settle()
        self.s.save()
        self.s.update()

    def step(self):
        self.s.update()

    # ---- front panel
    def reset(self):
        self.sw['SW8'].push(True)
        self.step()
        self.sw['SW8'].push(False)
        self.step()

    def program(self, mem):
        self.sw['SW6'].spdt('A')          # PROG: SW6 pulls PROG low
        self.step()
        for addr, val in enumerate(mem):
            self.set_dip('SW5', 4, 'DIP_A', addr)
            self.set_dip('SW3', 8, 'DIP_D', val)
            self.step()
            self.sw['SW4'].push(True)
            self.step()
            self.sw['SW4'].push(False)
            self.step()
        self.sw['SW6'].spdt('C')          # back to RUN
        self.step()

    def set_dip(self, ref, n, prefix, value):
        """Close (ON = logic 0) exactly the switches whose net carries a 0 bit of value.
        Which switch drives which bit is read from the board netlist, not assumed."""
        sw = self.sw[ref]
        closed = set()
        for k in range(1, n + 1):
            a, b = k, 2 * n + 1 - k
            net = (sw.net(b) if sw.net(a) == 'GND' else sw.net(a)).split('/')[-1]
            bit = int(net[len(prefix):])
            if not value >> bit & 1:
                closed.add((a, b))
        sw.closed = closed

    def clock(self):
        self.clk.q = 1
        self.step()
        self.clk.q = 0
        self.step()

    def read_display(self):
        chars = {}
        for _ in range(8):                # scan: U39 drives the 74LS76 digit counter
            self.mux.q ^= 1
            self.step()
            for k in range(4):
                if self.s.get('DIG%d_CC' % k) == 0:
                    seg = sum(self.s.get('SEG_' + n) << (6 - i) for i, n in enumerate(SEG_ORDER[:7]))
                    chars[k] = roms.SEG_TO_CHAR.get(seg, '?')
        return ''.join(chars.get(k, '?') for k in (3, 2, 1, 0))

    def run(self, max_cycles=2000):
        outs = []
        last = self.s.word('OUT_', 8)
        for c in range(max_cycles):
            if self.s.get('HLT'):
                return outs, c
            self.clock()
            v = self.s.word('OUT_', 8)
            if v != last:
                outs.append(v)
                last = v
        return outs, None


TESTS = [
    ('LDA/ADD/OUT/HLT: 28 + 14', [(0, 'LDA 14'), (1, 'ADD 15'), (2, 'OUT'), (3, 'HLT'), (14, 28), (15, 14)],
     [42], ' 42'),
    ('SUB/JZ/JMP countdown from 5', [(0, 'LDA 15'), (1, 'OUT'), (2, 'SUB 14'), (3, 'JZ 5'), (4, 'JMP 1'),
                                     (5, 'HLT'), (14, 1), (15, 5)], [5, 4, 3, 2, 1], '  1'),
    ('LDI/STA/ADD/JC count past 255', [(0, 'LDI 1'), (1, 'STA 14'), (2, 'LDA 15'), (3, 'ADD 14'), (4, 'OUT'),
                                       (5, 'JC 7'), (6, 'JMP 3'), (7, 'HLT'), (15, 252)],
     [253, 254, 255, 0], '  0'),
]


def main():
    b = Board()
    ok_all = True
    print('Netlist:', NETLIST)
    print('555 modes detected:', {r: p.mode for r, p in b.s.parts.items() if hasattr(p, 'mode')})
    print('RC edge detector:', [(r, p.src.split('/')[-1], p.dst.split('/')[-1])
                                for r, p in b.s.parts.items() if type(p).__name__ == 'EdgeCap'])
    for name, prog, want_out, want_disp in TESTS:
        mem = roms.assemble(prog)
        try:
            b.program(mem)
            ram = [b.s.parts['U24'].mem[a] | b.s.parts['U25'].mem[a] << 4 for a in range(16)]
            ram_ok = ram == mem
            b.reset()
            outs, cycles = b.run()
            disp = b.read_display().rstrip('?')
        except BusFight as e:
            print('FAIL  %-34s bus fight: %s' % (name, e))
            ok_all = False
            continue
        good = ram_ok and outs == want_out and cycles is not None and disp.strip() == want_disp.strip()
        ok_all &= good
        print('%s  %-34s RAM %s | OUT %s | display "%s" | halted after %s clocks'
              % ('PASS' if good else 'FAIL', name, 'ok' if ram_ok else 'MISMATCH %s' % ram,
                 outs, disp, cycles))
    print('\nALL TESTS PASSED' if ok_all else '\nSOME TESTS FAILED')
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
