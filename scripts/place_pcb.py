"""Phase 4a: floorplan placement, outline, mounting holes, GND/VCC planes, silkscreen.

Run with KiCad's Python:
  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" scripts/place_pcb.py

Re-runnable before routing: board-level drawings, texts and zones are rebuilt each run.
Refuses to run if the board already has tracks (so routing is never thrown away).
"""
import os
import sys
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')
mm, MM = pcbnew.FromMM, pcbnew.ToMM

COMPACT = '--compact' in sys.argv
IC_GAP = 6.5 if COMPACT else 9.0     # routing channel between DIPs
GAP = 2.5 if COMPACT else 3.0
ROW_GAP = 3.5 if COMPACT else 5.0
HEADER = 5.5 if COMPACT else 7.0     # module title band
PAD = 2.5 if COMPACT else 3.0        # inner margin of a module box
COLW_ARG = [float(a.split('=')[1]) for a in sys.argv if a.startswith('--colw=')]

TITLES = {
    '01_Clock_Module': 'CLOCK', '02_A_Register': 'A REGISTER', '03_B_Register': 'B REGISTER',
    '04_Instruction_Register': 'INSTRUCTION REGISTER', '05_ALU_and_Flags': 'ALU & FLAGS',
    '06_MAR': 'MAR', '07_RAM': 'RAM', '08_Program_Counter': 'PROGRAM COUNTER',
    '09_Output_Register': 'OUTPUT', '10_Control_Logic': 'CONTROL LOGIC & MICROCODE',
    'POWER': '5V POWER', 'BUS': 'BUS',
}
SW_LABELS = {'SW1': 'STEP', 'SW2': 'AUTO/MANUAL', 'RV1': 'CLOCK SPEED', 'SW3': 'DATA', 'SW4': 'WRITE',
             'SW5': 'ADDRESS', 'SW6': 'RUN/PROG', 'SW7': 'SIGNED', 'SW8': 'RESET', 'SW9': 'POWER',
             'J1': '5V DC IN'}
CW_NAMES = ['HLT', 'MI', 'RI', 'RO', 'IO', 'II', 'AI', 'AO', 'EO', 'SU', 'BI', 'OI', 'CE', 'CO', 'J', 'FI']


def bbox(fp):
    b = fp.GetBoundingBox(False)
    return MM(b.GetLeft()), MM(b.GetTop()), MM(b.GetWidth()), MM(b.GetHeight())


def put(fp, x, y, rot=None):
    """Move fp so its bounding box top-left lands on (x, y)."""
    if rot is not None:
        fp.SetOrientationDegrees(rot)
    l, t, w, h = bbox(fp)
    fp.Move(pcbnew.VECTOR2I(mm(x - l), mm(y - t)))
    return w, h


def module_of(fp):
    s = fp.GetSheetname().strip('/')
    return s or 'ROOT'


def pad_nets(fp):
    return {p.GetNumber(): p.GetNetname() for p in fp.Pads()}


class Flow:
    """Row-based packer inside a module box."""

    def __init__(self, x, y, width):
        self.x0, self.y0, self.w = x, y, width
        self.cx, self.cy, self.rowh = x, y, 0.0
        self.maxx = x

    def newrow(self, gap=ROW_GAP):
        if self.rowh:
            self.cy += self.rowh + gap
        self.cx, self.rowh = self.x0, 0.0

    def add(self, w, h, gap=GAP):
        if self.cx > self.x0 and self.cx + w > self.x0 + self.w:
            self.newrow()
        x, y = self.cx, self.cy
        self.cx += w + gap
        self.rowh = max(self.rowh, h)
        self.maxx = max(self.maxx, x + w)
        return x, y

    def bottom(self):
        return self.cy + self.rowh


def layout_module(name, fps, x, y, width, board):
    """Place one module's footprints in a box starting at (x, y). Returns (box_w, box_h)."""
    by_ref = {f.GetReference(): f for f in fps}
    ics = sorted([f for f in fps if f.GetReference().startswith('U')
                  and not f.GetFPIDAsString().startswith('Display')], key=lambda f: int(f.GetReference()[1:]))
    leds = sorted([f for f in fps if f.GetReference().startswith('D')], key=lambda f: int(f.GetReference()[1:]))
    used = set()

    # LED -> its series resistor (shares a 2-node net)
    netcount = {}
    for f in fps:
        for n in pad_nets(f).values():
            netcount[n] = netcount.get(n, 0) + 1
    pair = {}
    for d in leds:
        for n in pad_nets(d).values():
            if n in ('VCC', 'GND') or netcount.get(n) != 2:
                continue
            for f in fps:
                if f is not d and f.GetReference().startswith('R') and n in pad_nets(f).values():
                    pair[d.GetReference()] = f
    # decoupling caps (0.1uF on VCC/GND), one per IC in order
    decaps = [f for f in fps if f.GetReference().startswith('C') and f.GetValue() == '0.1uF'
              and set(pad_nets(f).values()) == {'VCC', 'GND'}]
    decaps.sort(key=lambda f: int(f.GetReference()[1:]))

    fl = Flow(x + PAD, y + HEADER, width - 2 * PAD)
    # --- row(s) of ICs with their decoupling cap just above the VCC pin
    for k, ic in enumerate(ics):
        w, h = bbox(ic)[2:]
        cap = decaps[k] if k < len(decaps) else None
        ch = 0
        if cap:
            cap.SetOrientationDegrees(0)
            ch = bbox(cap)[3] + 1.0
        px, py = fl.add(max(w, bbox(cap)[2] if cap else 0), h + ch, gap=IC_GAP)
        put(ic, px, py + ch)
        used.add(ic.GetReference())
        if cap:
            put(cap, px, py)
            used.add(cap.GetReference())

    def group_break(need):
        """Start a new row unless compact mode can fit the whole next group on this row."""
        if not COMPACT or fl.cx + need > fl.x0 + fl.w:
            fl.newrow()

    # --- displays in a neat row
    disp = sorted([f for f in fps if f.GetFPIDAsString().startswith('Display')], key=lambda f: f.GetReference())
    group_break(sum(bbox(f)[2] + 4.0 for f in disp))
    for f in disp:
        w, h = bbox(f)[2:]
        px, py = fl.add(w, h, gap=4.0)
        put(f, px, py)
        used.add(f.GetReference())
    # --- LED bank(s): LED on top, its resistor vertical underneath (kept together on one row)
    group_break(min(len(leds) * 5.3, fl.w))
    for d in leds:
        r = pair.get(d.GetReference())
        d.SetOrientationDegrees(0)
        dw, dh = bbox(d)[2:]
        rw = rh = 0
        if r:
            r.SetOrientationDegrees(90)
            rw, rh = bbox(r)[2:]
        px, py = fl.add(max(dw, rw), dh + 1.0 + rh, gap=2.2)
        put(d, px, py)
        used.add(d.GetReference())
        if r:
            put(r, px + (max(dw, rw) - rw) / 2, py + dh + 1.0)
            used.add(r.GetReference())
    group_break(12.0)
    # --- everything else (switches, pots, timing parts, pull-downs, decoupling extras)
    rest = [f for f in fps if f.GetReference() not in used and not f.GetReference().startswith('H')]
    order = {'S': 0, 'R': 2, 'C': 3}
    rest.sort(key=lambda f: (order.get(f.GetReference()[0], 1), f.GetReference()))
    for f in rest:
        if f.GetReference().startswith('R'):
            f.SetOrientationDegrees(90)
        w, h = bbox(f)[2:]
        px, py = fl.add(w, h, gap=GAP)
        put(f, px, py)
        used.add(f.GetReference())
    fl.newrow()
    return width, fl.bottom() - y + PAD - ROW_GAP + 2


def silk_box(board, x, y, w, h, title):
    rect = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    rect.SetLayer(pcbnew.F_SilkS)
    rect.SetStart(pcbnew.VECTOR2I(mm(x), mm(y)))
    rect.SetEnd(pcbnew.VECTOR2I(mm(x + w), mm(y + h)))
    rect.SetWidth(mm(0.25))
    board.Add(rect)
    silk_text(board, title, x + 2, y + 3.2, 2.0, bold=True, left=True)


def silk_text(board, s, x, y, size=1.0, bold=False, left=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * (0.2 if bold else 0.15)))
    if left:
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    board.Add(t)


def plane(board, layer, netname, x0, y0, x1, y1):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(netname))
    z.SetIsRuleArea(False)
    z.SetLocalClearance(mm(0.3))
    z.SetMinThickness(mm(0.25))
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline()
    ol.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(mm(px), mm(py))
    z.SetZoneName(netname + '_PLANE')
    board.Add(z)
    return z


def main():
    board = pcbnew.LoadBoard(PCB)
    if len(board.GetTracks()) and '--force' not in sys.argv:
        sys.exit('board has tracks; refusing to re-place (pass --force to discard routing)')
    for t in list(board.GetTracks()):
        board.Remove(t)
    for d in list(board.GetDrawings()):
        board.Remove(d)
    for z in list(board.Zones()):
        board.Remove(z)

    mods = {}
    for fp in board.GetFootprints():
        mods.setdefault(module_of(fp), []).append(fp)
    root = {f.GetReference(): f for f in mods.pop('ROOT')}

    OX, OY = 10.0, 10.0        # board origin offset in the KiCad canvas
    M = 7.0 if COMPACT else 9.0            # edge margin (mounting holes live here)
    COLW = COLW_ARG[0] if COLW_ARG else (118.0 if COMPACT else 150.0)
    SPINE = 27.0 if COMPACT else 34.0
    two_layer = board.GetCopperLayerCount() == 2
    LX = OX + M
    SX = LX + COLW + 3
    RX = SX + SPINE + 3
    boxes = []

    # ---- power input block (top-left), then left column
    pw = [root[r] for r in ('J1', 'SW9', 'C24', 'C25', 'R105', 'D86')]
    y = OY + M
    fl = Flow(LX + PAD, y + HEADER, COLW - 2 * PAD)
    for f in pw:
        if f.GetReference() == 'R105':
            f.SetOrientationDegrees(90)
        if f.GetReference() == 'J1':
            f.SetOrientationDegrees(0)
        w, h = bbox(f)[2:]
        px, py = fl.add(w, h, gap=6)
        put(f, px, py)
    h = fl.bottom() - y + PAD
    boxes.append((LX, y, COLW, h, TITLES['POWER']))
    y += h + 3

    def column(names, x, y):
        for n in names:
            w, h = layout_module(n, mods[n], x, y, COLW, board)
            boxes.append((x, y, COLW, h, TITLES[n]))
            y += h + 3
        return y

    yl = column(['01_Clock_Module', '06_MAR', '07_RAM', '04_Instruction_Register'], LX, y)
    yr = column(['08_Program_Counter', '02_A_Register', '05_ALU_and_Flags', '03_B_Register',
                 '09_Output_Register'], RX, OY + M)

    # ---- bus spine: pull-downs + bus LEDs stacked at the top of the spine
    sy = OY + M
    fl = Flow(SX + PAD, sy + HEADER, SPINE - 2 * PAD)
    for n in range(8):
        d, r, p = root['D%d' % (2 + n)], root['R%d' % (16 + n)], root['R%d' % (8 + n)]
        d.SetOrientationDegrees(90)
        r.SetOrientationDegrees(0)
        p.SetOrientationDegrees(0)
        fl.newrow(gap=1.5)
        px, py = fl.add(bbox(d)[2], bbox(d)[3], gap=1.5)
        put(d, px, py)
        px, py = fl.add(bbox(r)[2], bbox(r)[3], gap=1.5)
        put(r, px, py)
        fl.newrow(gap=1.0)
        px, py = fl.add(bbox(p)[2], bbox(p)[3])
        put(p, px + 4, py)
    bh = fl.bottom() - sy + PAD
    boxes.append((SX, sy, SPINE, bh, 'DATA BUS'))
    silk_text(board, 'BUS 0..7', SX + SPINE / 2, sy + bh + 4, 1.5, bold=True)

    # ---- bottom: control logic across the full width
    yb = max(yl, yr)
    full = RX + COLW - LX
    w, h = layout_module('10_Control_Logic', mods['10_Control_Logic'], LX, yb, full, board)
    boxes.append((LX, yb, full, h, TITLES['10_Control_Logic']))
    W = RX + COLW + M - OX
    H = yb + h + M - OY

    # ---- outline + mounting holes
    edge = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetStart(pcbnew.VECTOR2I(mm(OX), mm(OY)))
    edge.SetEnd(pcbnew.VECTOR2I(mm(OX + W), mm(OY + H)))
    edge.SetWidth(mm(0.1))
    board.Add(edge)
    for k, (hx, hy) in enumerate(((OX + 4.5, OY + 4.5), (OX + W - 4.5, OY + 4.5),
                                  (OX + 4.5, OY + H - 4.5), (OX + W - 4.5, OY + H - 4.5))):
        f = root['H%d' % (k + 1)]
        f.SetPosition(pcbnew.VECTOR2I(mm(hx), mm(hy)))

    # ---- silkscreen: module boxes, titles, control labels
    for b in boxes:
        silk_box(board, *b)
    for ref, label in SW_LABELS.items():
        f = board.FindFootprintByReference(ref)
        l, t, w, h = bbox(f)
        silk_text(board, label, l + w / 2, t + h + 1.6, 1.2, bold=True)
    for k, name in enumerate(CW_NAMES):
        r = board.FindFootprintByReference('R%d' % (76 + k))
        l, t, w, h = bbox(r)
        silk_text(board, name, l + w / 2, t + h + 1.5, 1.2, bold=True)
    rev = 'rev 2.0' if two_layer else 'rev 1.0'
    silk_text(board, '8-BIT BREADBOARD COMPUTER  -  PCB EDITION  ' + rev, OX + W / 2, OY + H - 2.6, 1.8, bold=True)

    if not two_layer:
        # ---- planes: In1.Cu = GND, In2.Cu = VCC (whole board)
        plane(board, pcbnew.In1_Cu, 'GND', OX + 0.5, OY + 0.5, OX + W - 0.5, OY + H - 0.5)
        plane(board, pcbnew.In2_Cu, 'VCC', OX + 0.5, OY + 0.5, OX + W - 0.5, OY + H - 0.5)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # (2-layer: GND is poured on F.Cu and B.Cu by finish_pcb.py after routing)
    pcbnew.SaveBoard(PCB, board)
    print('board %.1f x %.1f mm' % (W, H))


if __name__ == '__main__':
    main()
