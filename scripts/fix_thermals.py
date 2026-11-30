"""Give GND pads that DRC reports as 'starved_thermal' a solid connection to the GND pour.

On the 2-layer board these pads are already joined by routed GND tracks, which leave no room
for two thermal spokes; a solid pad-to-pour connection is the usual fix. Refills the pours.
"""
import json
import os
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
rep = json.load(open(os.path.join(ROOT, 'output', 'drc_phase4.json')))
targets = set()
for v in rep['violations']:
    if v['type'] != 'starved_thermal':
        continue
    for i in v['items']:
        d = i['description']            # e.g. "PTH pad 1 [GND] of U34"
        if d.startswith('PTH pad '):
            num = d.split()[2]
            ref = d.rsplit(' of ', 1)[1]
            targets.add((ref, num))
b = pcbnew.LoadBoard(PCB)
n = 0
for ref, num in sorted(targets):
    fp = b.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetNumber() == num:
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print('solid-connected pads:', n, sorted(targets))
