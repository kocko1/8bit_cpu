"""Record a half-clock-by-half-clock signal trace of the board running the test programs.

  python sim/trace.py   ->  sim/trace.json

Every value comes from nets of the simulated board netlist (LED nets, bus, control word),
so the visualiser replays what the real wiring does.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import roms  # noqa: E402
from run_tests import Board, TESTS  # noqa: E402

CW = ['HLT', 'CW_MI', 'RI', 'CW_RO', 'CW_IO', 'CW_II', 'CW_AI', 'CW_AO',
      'CW_EO', 'SU', 'CW_BI', 'OI', 'CE', 'CW_CO', 'CW_J', 'CW_FI']

INFO = {
    'LDA/ADD/OUT/HLT: 28 + 14': ('Add two numbers', 'Loads 28 from address 14, adds 14 from address 15, shows the sum.'),
    'SUB/JZ/JMP countdown from 5': ('Count down', 'Subtracts 1 in a loop and shows each value until the zero flag stops it.'),
    'LDI/STA/ADD/JC count past 255': ('Count past 255', 'Adds 1 to 252 until the carry flag fires when the byte wraps to 0.'),
}


def frame(b, clk, disp):
    s = b.s
    g = s.get
    return {
        'clk': clk,
        'bus': s.word('BUS_', 8),
        'a': s.word('A_', 8),
        'b': s.word('B_', 8),
        'sum': s.word('SUM_', 8),
        'pc': s.word('PC_', 4),
        'mar': s.word('A', 4),
        'ir': s.word('IR_', 8),
        'step': s.word('T_Q', 3),
        'cw': sum(g(n) << (15 - i) for i, n in enumerate(CW)),
        'cf': g('CF'), 'zf': g('ZF'),
        'out': s.word('OUT_', 8),
        'disp': disp,
        'ram': [s.parts['U24'].mem[a] | s.parts['U25'].mem[a] << 4 for a in range(16)],
    }


def record(b, prog_lines, max_clocks=400):
    mem = roms.assemble(prog_lines)
    b.program(mem)
    b.reset()
    frames = []
    disp = b.read_display()
    frames.append(frame(b, 0, disp))
    last_out = b.s.word('OUT_', 8)
    for _ in range(max_clocks):
        if b.s.get('HLT'):
            break
        for level in (1, 0):
            b.clk.q = level
            b.step()
            if b.s.word('OUT_', 8) != last_out:
                last_out = b.s.word('OUT_', 8)
                disp = b.read_display()
            frames.append(frame(b, b.s.get('CLK'), disp))
    listing = []
    for addr, ins in prog_lines:
        listing.append({'addr': addr, 'text': ins if isinstance(ins, str) else str(ins), 'data': isinstance(ins, int)})
    return mem, listing, frames


def main():
    b = Board()
    out = []
    for name, prog, _, _ in TESTS:
        title, blurb = INFO[name]
        mem, listing, frames = record(b, prog)
        out.append({'title': title, 'blurb': blurb, 'listing': listing, 'mem': mem, 'frames': frames})
        print('%-16s %4d half-cycles, final display "%s"' % (title, len(frames), frames[-1]['disp']))
    with open(os.path.join(HERE, 'trace.json'), 'w') as f:
        json.dump(out, f, separators=(',', ':'))
    print('wrote', os.path.getsize(os.path.join(HERE, 'trace.json')) // 1024, 'KB')


if __name__ == '__main__':
    main()
