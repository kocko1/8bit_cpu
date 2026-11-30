"""Widen autorouter neck-down segments to the 0.2 mm board minimum, then refill planes."""
import os
import pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
b = pcbnew.LoadBoard(PCB)
n = 0
for t in b.GetTracks():
    if t.GetClass() == 'PCB_TRACK' and t.GetWidth() < pcbnew.FromMM(0.2):
        t.SetWidth(pcbnew.FromMM(0.2))
        n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print('widened', n)
