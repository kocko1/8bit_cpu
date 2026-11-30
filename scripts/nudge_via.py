"""Move vias named in DRC clearance violations a few microns away from the offending track,
dragging the end points of their own net's tracks along so connectivity is kept."""
import json, math, os, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
rep = json.load(open(os.path.join(ROOT, 'output', 'drc_phase4.json')))
b = pcbnew.LoadBoard(PCB)
items = {t.m_Uuid.AsString(): t for t in b.GetTracks()}
for v in rep['violations']:
    if v['type'] != 'clearance':
        continue
    objs = [items.get(i['uuid']) for i in v['items']]
    via = next((o for o in objs if o and o.GetClass() == 'PCB_VIA'), None)
    trk = next((o for o in objs if o and o.GetClass() == 'PCB_TRACK'), None)
    if not via or not trk:
        continue
    p = via.GetPosition()
    a, c = trk.GetStart(), trk.GetEnd()
    dx, dy = c.x - a.x, c.y - a.y
    L2 = dx * dx + dy * dy or 1
    t = max(0, min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L2))
    qx, qy = a.x + t * dx, a.y + t * dy
    ux, uy = p.x - qx, p.y - qy
    d = math.hypot(ux, uy) or 1
    step = pcbnew.FromMM(0.02)
    mv = pcbnew.VECTOR2I(int(ux / d * step), int(uy / d * step))
    for o in b.GetTracks():
        if o.GetClass() == 'PCB_TRACK' and o.GetNetCode() == via.GetNetCode():
            if o.GetStart() == p:
                o.SetStart(p + mv)
            if o.GetEnd() == p:
                o.SetEnd(p + mv)
    via.SetPosition(p + mv)
    print('moved via', via.GetNetname(), 'by 20 um')
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
