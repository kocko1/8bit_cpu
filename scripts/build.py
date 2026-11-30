"""Generate the 8bit_computer KiCad project.

Run:  python build.py      (from this scripts/ folder)
Re-running is safe: UUIDs are deterministic.
"""
import json
import os
from kischem import Schematic, uid, snap, PROJECT
import modules
import modules2
import customlib

OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FP_R = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
FP_LED = 'LED_THT:LED_D3.0mm'

BUS = ['BUS_%d' % i for i in range(8)]


def I(*names):
    return [(n, 'input') for n in names]


def O(*names):
    return [(n, 'output') for n in names]


def B(*names):
    return [(n, 'bidirectional') for n in names]


# (file stem, left pins (inputs), right pins (outputs / bidirectional))
SHEETS = [
    ('01_Clock_Module', I('HLT'), O('CLK', '~{CLK}')),
    ('02_A_Register', I('CLK', 'CLR', '~{AI}', '~{AO}'), B(*BUS) + O(*['A_%d' % i for i in range(8)])),
    ('03_B_Register', I('CLK', 'CLR', '~{BI}', '~{BO}'), B(*BUS) + O(*['B_%d' % i for i in range(8)])),
    ('04_Instruction_Register', I('CLK', 'CLR', '~{II}', '~{IO}'), B(*BUS) + O(*['IR_%d' % i for i in range(4, 8)])),
    ('05_ALU_and_Flags', I('CLK', 'CLR', '~{EO}', 'SU', '~{FI}') + I(*['A_%d' % i for i in range(8)])
     + I(*['B_%d' % i for i in range(8)]), B(*BUS) + O('CF', 'ZF')),
    ('06_MAR', I('CLK', 'CLR', '~{MI}') + I(*BUS[:4]), O('A0', 'A1', 'A2', 'A3', 'PROG')),
    ('07_RAM', I('CLK', 'PROG', 'RI', '~{RO}', 'A0', 'A1', 'A2', 'A3'), B(*BUS)),
    ('08_Program_Counter', I('CLK', '~{CLR}', 'CE', '~{CO}', '~{J}'), B(*BUS[:4])),
    ('09_Output_Register', I('CLK', '~{CLR}', 'OI') + I(*BUS), []),
    ('10_Control_Logic', I('~{CLK}', 'IR_4', 'IR_5', 'IR_6', 'IR_7', 'CF', 'ZF'),
     O('CLR', '~{CLR}', 'HLT', '~{MI}', 'RI', '~{RO}', '~{IO}', '~{II}', '~{AI}', '~{AO}',
       '~{EO}', 'SU', '~{BI}', 'OI', 'CE', '~{CO}', '~{J}', '~{FI}')),
]

# Floorplan-ish placement on the root sheet (x, y in mm on A2)
ROOT_POS = {
    '01_Clock_Module': (60, 40), '06_MAR': (60, 75), '07_RAM': (60, 120), '04_Instruction_Register': (60, 175),
    '08_Program_Counter': (190, 40), '02_A_Register': (190, 80), '05_ALU_and_Flags': (190, 145),
    '03_B_Register': (190, 230), '09_Output_Register': (190, 290),
    '10_Control_Logic': (330, 40),
}
SHEET_W = 40.64
ROOT_UUID = uid('file', PROJECT)


def child_skeleton(stem, left, right, page):
    """Empty sub-sheet carrying only its hierarchical interface labels (Phase 1)."""
    sc = Schematic(stem, stem.replace('_', ' ')[3:], paper='A3', root_uuid=ROOT_UUID,
                   sheet_path=uid('sheet', stem + '.kicad_sch'))
    sc.uuid = uid('file', stem)
    for i, (n, t) in enumerate(left):
        sc.label(n, 25.4, 30.48 + i * 2.54, 180, kind='hierarchical_label', shape=t)
    for i, (n, t) in enumerate(right):
        sc.label(n, 393.7, 30.48 + i * 2.54, 0, kind='hierarchical_label', shape=t)
    sc.text('%s - interface only (Phase 1). Circuit added in Phase 2.' % stem, 25.4, 20.32, 2.0, bold=True)
    return sc


def build_root():
    r = Schematic(PROJECT, '8-bit Computer - Top Level', paper='A2', page=1)
    r.uuid = ROOT_UUID

    # ---------------------------------------------------------------- sheets
    for page, (stem, left, right) in enumerate(SHEETS, start=2):
        x, y = ROOT_POS[stem]
        _, ends, _ = r.sheet(stem, stem + '.kicad_sch', x, y, SHEET_W, left, right, page)
        for name, px, py, ang in ends:
            ex = px + (-5.08 if ang == 180 else 5.08)
            r.wire((px, py), (ex, py))
            if stem == '03_B_Register' and name == '~{BO}':
                # B register output is never enabled (as in the original overview): tie ~BO high
                r.power('VCC', ex, py)
            else:
                r.label(name, ex, py, ang)

    # -------------------------------------------------- bus activity LEDs
    # BUS_n -> 10k pull-down (R8..R15) and LED (D2..D9) + 220R (R16..R23) to GND
    bx, by = 330, 210
    r.text('Data bus pull-downs & bus LEDs', bx - 5, by - 12, 2.0, bold=True)
    for n in range(8):
        x = bx + n * 10.16
        rp = 'R%d' % (8 + n)
        r.symbol('Device:R', rp, '10k', x, by, footprint=FP_R)
        r.connect(rp, 1, 'BUS_%d' % n, stub=2.54)
        r.connect(rp, 2, 'GND')
        d = 'D%d' % (2 + n)
        r.symbol('Device:LED', d, 'RED', x + 2.54, by + 30.48, rot=90, footprint=FP_LED, field_angle=0,
                 ref_off=(2.54, 0), val_off=(4.826, 0), ref_just=None, val_just=None)
        r.connect(d, 2, 'BUS_%d' % n)
        rl = 'R%d' % (16 + n)
        r.symbol('Device:R', rl, '220', x + 2.54, by + 45.72, footprint=FP_R)
        a = r.pin(d, 1)
        b = r.pin(rl, 1)
        r.wire(a[:2], b[:2])
        r.connect(rl, 2, 'GND')

    # ------------------------------------------------------ 5 V power input
    px, py = 60, 250
    r.text('5V power input', px - 25, py - 25, 2.0, bold=True)
    r.rect(px - 30, py - 30, px + 105, py + 35)
    r.symbol('Connector:Barrel_Jack_Switch', 'J1', '5V DC 5.5x2.1mm', px - 10, py,
             footprint='Connector_BarrelJack:BarrelJack_Horizontal', ref_off=(-2.54, -6.35),
             val_off=(-7.62, 6.35))
    r.symbol('Switch:SW_SPDT', 'SW9', 'POWER', px + 15, py,
             footprint='Button_Switch_THT:SW_Slide_SPDT_Straight_CK_OS102011MS2Q',
             ref_off=(-2.54, -5.08), val_off=(-2.54, 5.08))
    j1 = r.pin('J1', 1)
    sw = r.pin('SW9', 2)
    r.wire(j1[:2], (j1[0] + 5.08, j1[1]), (j1[0] + 5.08, sw[1]), sw[:2])
    r.label('VIN', j1[0] + 5.08, j1[1] - 0.0, 0)
    r.connect('J1', 2, 'GND')
    r.connect('J1', 3, 'GND', stub=7.62)
    r.connect('SW9', 3, 'NC')
    r.connect('SW9', 1, 'VCC')

    # bulk capacitors
    for i, (ref, val, fp) in enumerate([('C24', '470uF 10V', 'Capacitor_THT:CP_Radial_D10.0mm_P5.00mm'),
                                        ('C25', '100uF 10V', 'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm')]):
        cx = px + 35 + i * 12.7
        r.symbol('Device:C_Polarized', ref, val, cx, py + 5.08, footprint=fp)
        r.connect(ref, 1, 'VCC')
        r.connect(ref, 2, 'GND')

    # power LED
    r.symbol('Device:R', 'R105', '1k', px + 62, py + 2.54, footprint=FP_R)
    r.connect('R105', 1, 'VCC')
    r.symbol('Device:LED', 'D86', 'GREEN', px + 62, py + 17.78, rot=90, footprint=FP_LED, field_angle=0,
             ref_off=(2.54, 0), val_off=(4.826, 0), ref_just=None, val_just=None)
    r.wire(r.pin('R105', 2)[:2], r.pin('D86', 2)[:2])
    r.connect('D86', 1, 'GND')
    r.text('PWR', px + 66, py + 25, 1.27)

    # power flags
    fx = px + 80
    r.power('PWR_FLAG', fx, py - 10.16)
    r.wire((fx, py - 10.16), (fx, py - 5.08))
    r.power('VCC', fx, py - 5.08, rot=180)
    r.power('PWR_FLAG', fx + 12.7, py + 10.16)
    r.wire((fx + 12.7, py + 10.16), (fx + 12.7, py + 15.24))
    r.power('GND', fx + 12.7, py + 15.24)

    # ------------------------------------------------------- mounting holes
    for i in range(4):
        r.symbol('Mechanical:MountingHole', 'H%d' % (i + 1), 'M3', px - 20 + i * 15.24, py + 50,
                 footprint='MountingHole:MountingHole_3.2mm_M3', in_bom=False, ref_off=(2.54, -1.27), val_off=(2.54, 1.27))
    r.text('Mounting holes (M3, board corners)', px - 22, py + 42, 1.5, bold=True)
    return r


def write_project():
    sheets = [[ROOT_UUID, 'Root']] + [[uid('sheet', s + '.kicad_sch'), s] for s, _, _ in SHEETS]
    pro = {
        'board': {'design_settings': {'defaults': {}, 'rules': {
            'min_clearance': 0.2, 'min_track_width': 0.2, 'min_via_diameter': 0.6,
            'min_through_hole_diameter': 0.3, 'min_via_annular_width': 0.15}}},
        'meta': {'filename': PROJECT + '.kicad_pro', 'version': 3},
        'net_settings': {'classes': [
            {'name': 'Default', 'clearance': 0.2, 'track_width': 0.25, 'via_diameter': 0.6,
             'via_drill': 0.3, 'wire_width': 6, 'bus_width': 12, 'line_style': 0,
             'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': 0.25,
             'diff_pair_width': 0.2, 'diff_pair_via_gap': 0.25, 'pcb_color': 'rgba(0, 0, 0, 0.000)',
             'schematic_color': 'rgba(0, 0, 0, 0.000)', 'priority': 2147483647},
            {'name': 'Power', 'clearance': 0.2, 'track_width': 0.5, 'via_diameter': 0.8,
             'via_drill': 0.4, 'wire_width': 6, 'bus_width': 12, 'line_style': 0,
             'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': 0.25,
             'diff_pair_width': 0.2, 'diff_pair_via_gap': 0.25, 'pcb_color': 'rgba(0, 0, 0, 0.000)',
             'schematic_color': 'rgba(0, 0, 0, 0.000)', 'priority': 0}],
            'meta': {'version': 4},
            'netclass_assignments': None,
            'netclass_patterns': [{'netclass': 'Power', 'pattern': 'VCC'},
                                  {'netclass': 'Power', 'pattern': 'GND'},
                                  {'netclass': 'Power', 'pattern': '/VIN'}]},
        'sheets': sheets,
    }
    path = os.path.join(OUT, PROJECT + '.kicad_pro')
    if os.path.exists(path):
        # merge: keep everything KiCad / the PCB builder stored, refresh what this script owns
        with open(path) as f:
            old = json.load(f)
        old.setdefault('board', {}).setdefault('design_settings', {}).setdefault('rules', {}).update(
            pro['board']['design_settings']['rules'])
        old['meta'] = pro['meta']
        old['net_settings'] = pro['net_settings']
        old['sheets'] = sheets
        pro = old
    with open(path, 'w', newline='\n') as f:
        json.dump(pro, f, indent=2)


def module_sheet(stem, left, right, fn):
    sc = Schematic(stem, stem.replace('_', ' ')[3:], paper='A3', root_uuid=ROOT_UUID,
                   sheet_path=uid('sheet', stem + '.kicad_sch'))
    sc.uuid = uid('file', stem)
    sc.pwr_n = int(stem[:2]) * 1000   # power-symbol refs unique across sheets (#PWR1001...)
    sc.iface = {n: t for n, t in left + right}
    fn(sc)
    return sc


BUILT = {
    '01_Clock_Module': modules.clock_module,
    '02_A_Register': modules.a_register,
    '03_B_Register': modules.b_register,
    '04_Instruction_Register': modules.instruction_register,
    '05_ALU_and_Flags': modules.alu_and_flags,
    '06_MAR': modules.mar,
    '07_RAM': modules.ram,
    '08_Program_Counter': modules.program_counter,
    '09_Output_Register': modules2.output_register,
    '10_Control_Logic': modules2.control_logic,
}


def main():
    customlib.build()
    build_root().save(os.path.join(OUT, PROJECT + '.kicad_sch'))
    for page, (stem, left, right) in enumerate(SHEETS, start=2):
        if stem in BUILT:
            sc = module_sheet(stem, left, right, BUILT[stem])
        else:
            sc = child_skeleton(stem, left, right, page)
        sc.save(os.path.join(OUT, stem + '.kicad_sch'))
    write_project()


if __name__ == '__main__':
    main()
