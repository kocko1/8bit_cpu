"""Narrow tracks named in DRC clearance violations (0.25 -> 0.2 mm) to clear sub-micron misses."""
import json, os, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
rep = json.load(open(os.path.join(ROOT, 'output', 'drc_phase4.json')))
ids = {i['uuid'] for v in rep['violations'] if v['type'] == 'clearance' for i in v['items']}
b = pcbnew.LoadBoard(PCB)
n = 0
for t in b.GetTracks():
    if t.m_Uuid.AsString() in ids and t.GetClass() == 'PCB_TRACK' and t.GetWidth() > pcbnew.FromMM(0.2):
        t.SetWidth(pcbnew.FromMM(0.2))
        n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print('narrowed', n)
