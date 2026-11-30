"""Phase 3: create 8bit_computer.kicad_pcb from the schematic netlist (KiCad's bundled Python).

Run with KiCad's interpreter:
  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" scripts/build_pcb.py

Equivalent of Eeschema 'Update PCB from Schematic' for a fresh board: every footprint is
loaded from the stock libraries, linked to its schematic symbol (KIID path), and every pad
gets its net. Footprints are parked in one cluster per sheet; real placement is Phase 4.
Refuses to overwrite an existing board unless --force is given.
"""
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sexp  # noqa: E402

FPDIR = os.environ.get('KICAD_FOOTPRINT_DIR') or os.path.expandvars(
    r'%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\footprints')
NETLIST = os.path.join(ROOT, 'output', '8bit_computer.net')
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
mm = pcbnew.FromMM


def text(e, key):
    r = sexp.find(e, key)
    return r[0][1] if r and len(r[0]) > 1 else ''


STACKUP = '''		(stackup
			(layer "F.SilkS" (type "Top Silk Screen"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "In1.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 2" (type "core") (thickness 1.24) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "In2.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 3" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen"))
			(copper_finish "HAL lead-free")
			(dielectric_constraints no)
		)
'''


STACKUP_2 = '''		(stackup
			(layer "F.SilkS" (type "Top Silk Screen"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen"))
			(copper_finish "HAL lead-free")
			(dielectric_constraints no)
		)
'''

LAYERS = 2 if '--layers=2' in sys.argv else 4


def add_stackup(path):
    """pcbnew's SWIG API does not expose BOARD_STACKUP, so write the 1.6 mm stackup into (setup)."""
    s = open(path, encoding='utf-8').read()
    if '(stackup' in s:
        return
    i = s.index('\t(setup\n') + len('\t(setup\n')
    st = STACKUP if LAYERS == 4 else STACKUP_2
    open(path, 'w', encoding='utf-8', newline='\n').write(s[:i] + st + s[i:])


def main():
    if os.path.exists(PCB) and '--force' not in sys.argv:
        sys.exit('board exists; pass --force to rebuild it from scratch')
    net = sexp.parse(open(NETLIST, encoding='utf-8').read())
    comps = sexp.find(sexp.find(net, 'components')[0], 'comp')
    nets = sexp.find(sexp.find(net, 'nets')[0], 'net')

    board = pcbnew.CreateEmptyBoard()
    if LAYERS == 4:
        # ---- 4-layer stack: F.Cu signal / In1.Cu GND plane / In2.Cu VCC plane / B.Cu signal
        board.SetCopperLayerCount(4)
        board.SetLayerName(pcbnew.In1_Cu, 'GND')
        board.SetLayerName(pcbnew.In2_Cu, 'VCC')
        board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
        board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    else:
        # ---- 2-layer: signals + routed VCC on both sides, GND poured on both sides after routing
        board.SetCopperLayerCount(2)

    # ---- JLCPCB 4-layer standard capability (conservative)
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = mm(0.2)
    ds.m_MinClearance = mm(0.2)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_ViasMinAnnularWidth = mm(0.15)
    ds.m_HoleClearance = mm(0.25)
    ds.m_HoleToHoleMin = mm(0.5)
    ds.m_CopperEdgeClearance = mm(0.3)
    ds.m_SilkClearance = mm(0.0)

    # ---- nets
    netinfo = {}
    for n in nets:
        name = text(n, 'name')
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    pad_net = {}
    for n in nets:
        name = text(n, 'name')
        for node in sexp.find(n, 'node'):
            pad_net[(text(node, 'ref'), text(node, 'pin'))] = name

    # ---- footprints, parked by sheet
    by_sheet = {}
    for c in comps:
        names = sexp.find(c, 'sheetpath')[0]
        by_sheet.setdefault(text(names, 'names'), []).append(c)
    missing, placed = [], 0
    ox = 0.0
    for sheet in sorted(by_sheet):
        col, row, rowh, x0 = 0, 0, 0.0, ox
        cy = 0.0
        cx = x0
        for c in sorted(by_sheet[sheet], key=lambda c: (text(c, 'footprint'), text(c, 'ref'))):
            ref = text(c, 'ref')
            lib, name = text(c, 'footprint').split(':')
            fp = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + '.pretty'), name)
            if fp is None:
                missing.append(ref)
                continue
            fp.SetReference(ref)
            fp.SetValue(text(c, 'value'))
            fp.SetFPIDAsString(text(c, 'footprint'))
            sp = sexp.find(c, 'sheetpath')[0]
            tstamps = sexp.find(c, 'tstamps')
            sym_uuid = tstamps[-1][1] if tstamps else ''
            fp.SetPath(pcbnew.KIID_PATH(text(sp, 'tstamps') + sym_uuid))
            fp.SetSheetname(text(sp, 'names'))
            props = {text(p, 'name'): text(p, 'value') for p in sexp.find(c, 'property')}
            if 'Sheetfile' in props:
                fp.SetSheetfile(props['Sheetfile'])
            for pad in fp.Pads():
                key = (ref, pad.GetNumber())
                if key in pad_net:
                    pad.SetNet(netinfo[pad_net[key]])
            bb = fp.GetBoundingBox(False)
            w, h = pcbnew.ToMM(bb.GetWidth()) + 3, pcbnew.ToMM(bb.GetHeight()) + 3
            if cx + w > x0 + 150:
                cx, cy = x0, cy + rowh
                rowh = 0
            fp.SetPosition(pcbnew.VECTOR2I(mm(cx + w / 2), mm(cy + h / 2)))
            # keep the footprint origin offset in mind: centre bbox on the slot
            nb = fp.GetBoundingBox(False)
            fp.Move(pcbnew.VECTOR2I(mm(cx + w / 2) - nb.GetCenter().x, mm(cy + h / 2) - nb.GetCenter().y))
            cx += w
            rowh = max(rowh, h)
            board.Add(fp)
            placed += 1
        ox += 165

    board.BuildConnectivity()
    pcbnew.SaveBoard(PCB, board)
    add_stackup(PCB)
    print('footprints placed:', placed, 'of', len(comps))
    print('nets:', len(nets))
    print('missing footprints:', missing or 'none')


if __name__ == '__main__':
    main()
