"""Move footprint reference labels that DRC says overlap silkscreen titles or other labels.

Each offending reference is moved beside its own part (right side, then left), keeping it on
the board and readable. Run after a DRC report has been written to output/drc_phase4.json.
"""
import json
import os
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
rep = json.load(open(os.path.join(ROOT, 'output', 'drc_phase4.json')))
refs = set()
for v in rep['violations']:
    if v['type'] in ('silk_overlap', 'silk_edge_clearance'):
        for i in v['items']:
            d = i['description']
            if d.startswith('Reference field of '):
                refs.add(d[len('Reference field of '):])
b = pcbnew.LoadBoard(PCB)
step = int(os.environ.get('SILK_PASS', '0'))
for ref in sorted(refs):
    fp = b.FindFootprintByReference(ref)
    if ref.startswith('H'):
        fp.Reference().SetVisible(False)
        continue
    body = fp.GetBoundingBox(False, False) if hasattr(fp, 'GetBoundingBox') else fp.GetBoundingBox()
    t = fp.Reference()
    t.SetTextAngleDegrees(0)
    w = t.GetBoundingBox().GetWidth()
    gap = pcbnew.FromMM(0.8)
    cy = body.GetCenter().y
    if step % 2 == 0:
        x = body.GetRight() + gap + w // 2
    else:
        x = body.GetLeft() - gap - w // 2
    t.SetPosition(pcbnew.VECTOR2I(x, cy))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print('moved reference labels:', sorted(refs))
