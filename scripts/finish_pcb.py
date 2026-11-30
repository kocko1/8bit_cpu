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
if board.GetCopperLayerCount() == 2 and not any(z.GetNetname() == 'GND' for z in board.Zones()):
    # 2-layer: pour GND on both sides around the routing (fills the space the planes used to take)
    bb = board.GetBoardEdgesBoundingBox()
    inset = pcbnew.FromMM(0.5)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(board.FindNet('GND'))
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetThermalReliefGap(pcbnew.FromMM(0.3))
        z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((bb.GetLeft() + inset, bb.GetTop() + inset), (bb.GetRight() - inset, bb.GetTop() + inset),
                     (bb.GetRight() - inset, bb.GetBottom() - inset), (bb.GetLeft() + inset, bb.GetBottom() - inset)):
            ol.Append(x, y)
        z.SetZoneName('GND_POUR_' + board.GetLayerName(layer))
        board.Add(z)
    print('GND pours added on F.Cu and B.Cu')
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print('silkscreen tidied')
