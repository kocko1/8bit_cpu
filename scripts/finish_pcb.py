"""Phase 4c: cosmetic silkscreen clean-up that is safe after routing, then refill planes.

- DIP IC reference designators move inside the package outline (between the pin rows),
  so they no longer collide with the decoupling capacitor placed above each IC.
- Mounting-hole references are hidden (they sat on the board edge).
"""
import os
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')

board = pcbnew.LoadBoard(PCB)
for fp in board.GetFootprints():
    ref = fp.GetReference()
    lib = fp.GetFPIDAsString()
    if lib.startswith('Package_DIP'):
        pads = list(fp.Pads())
        cx = sum(p.GetPosition().x for p in pads) // len(pads)
        cy = sum(p.GetPosition().y for p in pads) // len(pads)
        t = fp.Reference()
        t.SetPosition(pcbnew.VECTOR2I(cx, cy))
        t.SetTextAngleDegrees(90)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.2), pcbnew.FromMM(1.2)))
        t.SetTextThickness(pcbnew.FromMM(0.18))
    if ref.startswith('H'):
        fp.Reference().SetVisible(False)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print('silkscreen tidied')
