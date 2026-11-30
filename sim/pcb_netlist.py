"""Write a netlist taken from the routed PCB itself (every pad's net), in the same format the
simulator reads, so the test programs can be run against the board file rather than the schematic.

  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" sim/pcb_netlist.py   ->  sim/pcb_board.net

Copper connectivity of those nets is what KiCad DRC checks (0 unconnected, no shorts), so a pass
here means: the routed board, as built, runs the programs.
"""
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), '8bit_computer.kicad_pcb')


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


b = pcbnew.LoadBoard(PCB)
comps, nets = [], {}
for fp in b.GetFootprints():
    comps.append('(comp (ref %s) (value %s))' % (q(fp.GetReference()), q(fp.GetValue())))
    for p in fp.Pads():
        n = p.GetNetname()
        if n:
            nets.setdefault(n, set()).add((fp.GetReference(), p.GetNumber()))
out = ['(export (version "E")', '(components'] + comps + [')', '(nets']
for i, (n, nodes) in enumerate(sorted(nets.items()), 1):
    out.append('(net (code "%d") (name %s) %s)' % (
        i, q(n), ' '.join('(node (ref %s) (pin %s))' % (q(r), q(p)) for r, p in sorted(nodes))))
out += [')', ')']
open(os.path.join(HERE, 'pcb_board.net'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
print('components:', len(comps), 'nets:', len(nets))
