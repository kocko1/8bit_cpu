"""Per-module schematic content (Phase 2).

Each function receives a kischem.Schematic whose .iface maps interface net
names to hierarchical-label shapes; any pin connected to such a net gets a
hierarchical label, everything else a local net label / power symbol.
Pin numbers follow the reference schematics (Ben Eater style 8-bit CPU).
"""

FP_R = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
FP_LED = 'LED_THT:LED_D3.0mm'
FP_C = 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm'
FP_CP = 'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm'
FP_DIP = {8: 'Package_DIP:DIP-8_W7.62mm', 14: 'Package_DIP:DIP-14_W7.62mm',
          16: 'Package_DIP:DIP-16_W7.62mm', 20: 'Package_DIP:DIP-20_W7.62mm',
          24: 'Package_DIP:DIP-24_W15.24mm'}
FP_POT = 'Potentiometer_THT:Potentiometer_Alps_RK09K_Single_Vertical'
FP_PUSH = 'Button_Switch_THT:SW_PUSH_6mm'
FP_SPDT = 'Button_Switch_THT:SW_Slide_SPDT_Straight_CK_OS102011MS2Q'

# power unit number and unused-gate layout for multi-unit 74xx parts
GATES = {
    '74LS04': {'pins': 14, 'power': 7, 'units': {1: ([1], 2), 2: ([3], 4), 3: ([5], 6), 4: ([9], 8),
                                                5: ([11], 10), 6: ([13], 12)}},
    '74LS08': {'pins': 14, 'power': 5, 'units': {1: ([1, 2], 3), 2: ([4, 5], 6), 3: ([9, 10], 8),
                                                4: ([12, 13], 11)}},
    '74LS32': {'pins': 14, 'power': 5, 'units': {1: ([1, 2], 3), 2: ([4, 5], 6), 3: ([9, 10], 8),
                                                4: ([12, 13], 11)}},
    '74LS00': {'pins': 14, 'power': 5, 'units': {1: ([1, 2], 3), 2: ([4, 5], 6), 3: ([9, 10], 8),
                                                4: ([12, 13], 11)}},
    '74LS02': {'pins': 14, 'power': 5, 'units': {1: ([2, 3], 1), 2: ([5, 6], 4), 3: ([8, 9], 10),
                                                4: ([11, 12], 13)}},
    '74LS86': {'pins': 14, 'power': 5, 'units': {1: ([1, 2], 3), 2: ([4, 5], 6), 3: ([9, 10], 8),
                                                4: ([12, 13], 11)}},
}
UNIT_LETTER = 'ABCDEFG'


def gate(sc, part, ref, unit, x, y, conns):
    sc.place('74xx:' + part, ref, part, x, y, conns, unit=unit, footprint=FP_DIP[GATES[part]['pins']],
             ref_off=(0, -6.35), val_off=(0, 6.35), val_just=None)


def gate_power_and_spares(sc, part, ref, x, y, used_units):
    """Power unit + every unused gate tied off (inputs to GND, output no-connect)."""
    g = GATES[part]
    sc.place('74xx:' + part, ref, part, x, y, {}, unit=g['power'], footprint=FP_DIP[g['pins']],
             ref_off=(2.54, -1.27), val_off=(2.54, 1.27))
    sc.connect(ref, 14, 'VCC', unit=g['power'])
    sc.connect(ref, 7, 'GND', unit=g['power'])
    spares = [u for u in g['units'] if u not in used_units]
    sy = y - 17.78 * (len(spares) - 1) / 2
    for u in spares:
        ins, out = g['units'][u]
        conns = {i: 'GND' for i in ins}
        conns[out] = 'NC'
        gate(sc, part, ref, u, x + 35.56, sy, conns)
        sy += 17.78


def passive(sc, lib, ref, value, x, y, n1, n2, fp=None, rot=0):
    fp = fp or {'Device:R': FP_R, 'Device:C': FP_C, 'Device:C_Polarized': FP_CP}[lib]
    sc.place(lib, ref, value, x, y, {1: n1, 2: n2}, rot=rot, footprint=fp)


def decoupling(sc, refs, x, y):
    for i, ref in enumerate(refs):
        passive(sc, 'Device:C', ref, '0.1uF', x + i * 10.16, y, 'VCC', 'GND')


def led_bank(sc, x, y, items, color, pitch=10.16):
    """items: list of (led_ref, res_ref, net). net -> LED anode, cathode -> 220R -> GND."""
    for i, (d, r, net) in enumerate(items):
        lx = x + i * pitch
        sc.symbol('Device:LED', d, color, lx, y, rot=90, footprint=FP_LED, field_angle=0,
                  ref_off=(2.54, 0), val_off=(4.826, 0), ref_just=None, val_just=None)
        sc.connect(d, 2, net)
        sc.symbol('Device:R', r, '220', lx, y + 15.24, footprint=FP_R)
        sc.wire(sc.pin(d, 1)[:2], sc.pin(r, 1)[:2])
        sc.connect(r, 2, 'GND')


def ic(sc, lib, ref, value, x, y, pins, conns):
    """DIP IC; reference/value go beside the VCC (top) and GND (bottom) pins."""
    from sexp import pins as lib_pins
    ys = [-p[2] for lst in lib_pins(lib).values() for p in lst]
    top, bot = min(ys), max(ys)
    sc.place(lib, ref, value, x, y, conns, footprint=FP_DIP[pins],
             ref_off=(5.08, top + 1.27), val_off=(5.08, bot - 0.635))


# --------------------------------------------------------------------------
# 01 Clock module
# --------------------------------------------------------------------------
def clock_module(sc):
    T = 'Timer:LM555xN'
    y = 70
    # ---- U1 astable (adjustable speed)
    sc.text('Astable (adjustable rate)', 35, 28, 2.0, bold=True)
    ic(sc, T, 'U1', 'LM555', 70, y, 8, {1: 'GND', 8: 'VCC', 4: 'VCC', 2: 'U1_TH', 6: 'U1_TH',
                                        7: 'U1_DIS', 5: 'U1_CV', 3: 'CLK_ASTABLE'})
    passive(sc, 'Device:R', 'R1', '1k', 40, y - 25, 'VCC', 'U1_DIS')
    passive(sc, 'Device:R', 'R2', '1k', 40, y + 10, 'U1_DIS', 'RV1_IN')
    sc.place('Device:R_Potentiometer', 'RV1', '1M', 40, y + 40, {1: 'U1_TH', 2: 'U1_TH', 3: 'RV1_IN'},
             footprint=FP_POT, ref_off=(-7.62, -1.27), val_off=(-7.62, 1.27))
    passive(sc, 'Device:C_Polarized', 'C6', '1uF', 55, y + 30, 'U1_TH', 'GND')
    passive(sc, 'Device:C', 'C5', '0.01uF', 85, y + 30, 'U1_CV', 'GND')

    # ---- U2 monostable (single-step, debounced push button)
    sc.text('Monostable (single step)', 135, 28, 2.0, bold=True)
    ic(sc, T, 'U2', 'LM555', 170, y, 8, {1: 'GND', 8: 'VCC', 4: 'VCC', 2: 'U2_TRIG', 6: 'U2_TH',
                                         7: 'U2_TH', 5: 'U2_CV', 3: 'CLK_MANUAL'})
    passive(sc, 'Device:R', 'R3', '1k', 140, y - 20, 'VCC', 'U2_TRIG')
    sc.place('Switch:SW_Push', 'SW1', 'STEP', 140, y + 10, {1: 'U2_TRIG', 2: 'GND'}, footprint=FP_PUSH,
             ref_off=(-2.54, -3.81), val_off=(-2.54, 3.81))
    passive(sc, 'Device:R', 'R4', '1M', 150, y + 30, 'VCC', 'U2_TH')
    passive(sc, 'Device:C', 'C3', '0.1uF', 162, y + 30, 'U2_TH', 'GND')
    passive(sc, 'Device:C', 'C2', '0.01uF', 185, y + 30, 'U2_CV', 'GND')

    # ---- U3 bistable (auto / manual select, debounced SPDT)
    sc.text('Bistable (auto / manual select)', 235, 28, 2.0, bold=True)
    ic(sc, T, 'U3', 'LM555', 280, y, 8, {1: 'GND', 8: 'VCC', 2: 'U3_TRIG', 4: 'U3_RST', 6: 'GND',
                                         7: 'NC', 5: 'U3_CV', 3: 'CLK_SELECT'})
    passive(sc, 'Device:R', 'R5', '1k', 240, y - 20, 'VCC', 'U3_TRIG')
    passive(sc, 'Device:R', 'R6', '1k', 252, y - 20, 'VCC', 'U3_RST')
    sc.place('Switch:SW_SPDT', 'SW2', 'AUTO/MANUAL', 245, y + 20, {2: 'GND', 1: 'U3_TRIG', 3: 'U3_RST'},
             footprint=FP_SPDT, ref_off=(-2.54, -5.08), val_off=(-2.54, 5.08))
    passive(sc, 'Device:C', 'C4', '0.01uF', 295, y + 30, 'U3_CV', 'GND')

    # ---- clock select / halt logic
    sc.text('Clock select & halt logic', 35, 128, 2.0, bold=True)
    gate(sc, '74LS08', 'U5', 1, 60, 145, {1: 'CLK_ASTABLE', 2: 'CLK_SELECT', 3: 'CLK_AUTO_G'})
    gate(sc, '74LS04', 'U4', 1, 60, 170, {1: 'CLK_SELECT', 2: 'CLK_SELECT_N'})
    gate(sc, '74LS08', 'U5', 2, 100, 170, {4: 'CLK_SELECT_N', 5: 'CLK_MANUAL', 6: 'CLK_MAN_G'})
    gate(sc, '74LS32', 'U6', 1, 140, 157, {1: 'CLK_AUTO_G', 2: 'CLK_MAN_G', 3: 'CLK_RAW'})
    gate(sc, '74LS04', 'U4', 4, 140, 190, {9: 'HLT', 8: 'HLT_N'})
    gate(sc, '74LS08', 'U5', 3, 180, 170, {9: 'CLK_RAW', 10: 'HLT_N', 8: 'CLK'})
    gate(sc, '74LS04', 'U4', 6, 220, 170, {13: 'CLK', 12: '~{CLK}'})
    led_bank(sc, 250, 160, [('D1', 'R7', 'CLK')], 'BLUE')

    # ---- power units, spare gates, decoupling
    sc.text('IC power & unused gates (inputs tied to GND)', 35, 208, 2.0, bold=True)
    gate_power_and_spares(sc, '74LS04', 'U4', 45, 245, {1, 4, 6})
    gate_power_and_spares(sc, '74LS08', 'U5', 140, 245, {1, 2, 3})
    gate_power_and_spares(sc, '74LS32', 'U6', 235, 245, {1})
    decoupling(sc, ['C10', 'C1'], 330, 175)
    sc.text('Decoupling', 328, 158, 1.5, bold=True)


# --------------------------------------------------------------------------
# 02/03/04 registers: 74LS245 bus driver + 2x 74LS173 + LED bank
# --------------------------------------------------------------------------
def gp_register(sc, refs, load, out, prefix, leds, cap, drive=None, colors=None, title='Register contents'):
    """refs = (245, 173 high nibble, 173 low nibble).
    drive: net for each 245 A-input bit 0..7 (default: the register outputs).
    colors: LED colour per bank position (bit 7 ... bit 0)."""
    u245, u_hi, u_lo = refs
    q = ['%s_%d' % (prefix, i) for i in range(8)]
    drive = drive or q
    conns = {1: 'VCC', 19: out, 10: 'GND', 20: 'VCC'}
    for i in range(8):
        conns[2 + i] = drive[i]       # A0..A7  pins 2..9
        conns[18 - i] = 'BUS_%d' % i  # B0..B7  pins 18..11
    sc.text('Bus transceiver (A->B, enabled by %s)' % out.replace('~{', '/').replace('}', ''), 40, 28, 2.0, bold=True)
    ic(sc, '8bit_computer:74LS245', u245, '74LS245', 75, 75, 20, conns)

    def reg(ref, x, base):
        c = {1: 'GND', 2: 'GND', 7: 'CLK', 9: load, 10: load, 15: 'CLR', 8: 'GND', 16: 'VCC'}
        for i in range(4):
            c[14 - i] = 'BUS_%d' % (base + i)   # D0..D3 pins 14..11
            c[3 + i] = q[base + i]              # Q0..Q3 pins 3..6
        ic(sc, '74xx:74LS173', ref, '74LS173', x, 75, 16, c)

    sc.text('Register: high nibble (%s), low nibble (%s)' % (u_hi, u_lo), 150, 28, 2.0, bold=True)
    reg(u_hi, 175, 4)
    reg(u_lo, 255, 0)
    sc.text('%s LEDs (bit 7 ... bit 0)' % title, 40, 128, 2.0, bold=True)
    colors = colors or ['RED'] * 8
    for i, (d, r) in enumerate(leds):
        led_bank(sc, 50 + i * 10.16, 145, [(d, r, q[7 - i])], colors[i])
    decoupling(sc, [cap], 330, 75)
    sc.text('Decoupling', 326, 58, 1.5, bold=True)


def a_register(sc):
    gp_register(sc, ('U7', 'U8', 'U9'), '~{AI}', '~{AO}', 'A',
                [('D%d' % (10 + i), 'R%d' % (24 + i)) for i in range(8)], 'C11')


def b_register(sc):
    gp_register(sc, ('U10', 'U11', 'U12'), '~{BI}', '~{BO}', 'B',
                [('D%d' % (18 + i), 'R%d' % (32 + i)) for i in range(8)], 'C12')


def instruction_register(sc):
    # Only the operand (low nibble IR_0..3) is driven back onto BUS_0..3; the
    # transceiver inputs for BUS_4..7 are tied to GND so those bits read as 0.
    # The opcode (IR_4..7) goes to the control logic.
    gp_register(sc, ('U13', 'U14', 'U15'), '~{II}', '~{IO}', 'IR',
                [('D%d' % (26 + i), 'R%d' % (40 + i)) for i in range(8)], 'C13',
                drive=['IR_0', 'IR_1', 'IR_2', 'IR_3', 'GND', 'GND', 'GND', 'GND'],
                colors=['BLUE'] * 4 + ['YELLOW'] * 4, title='Opcode (blue) / operand (yellow)')


# --------------------------------------------------------------------------
# 05 ALU (two 74LS283 adders, 74LS86 XOR for subtract) + flags register
# --------------------------------------------------------------------------
def alu_and_flags(sc):
    sc.text('B XOR SU (subtract)', 30, 28, 2.0, bold=True)
    gx = 55
    for n in range(8):
        ref = 'U18' if n < 4 else 'U16'
        unit = n % 4 + 1
        ins, out = GATES['74LS86']['units'][unit]
        gate(sc, '74LS86', ref, unit, gx, 45 + n * 17.78, {ins[0]: 'B_%d' % n, ins[1]: 'SU', out: 'BX_%d' % n})

    sc.text('8-bit adder (U21 low nibble, U20 high nibble)', 100, 28, 2.0, bold=True)
    A1 = {1: 5, 2: 3, 3: 14, 4: 12}
    B1 = {1: 6, 2: 2, 3: 15, 4: 11}
    S1 = {1: 4, 2: 1, 3: 13, 4: 10}
    for ref, base, y, cin, cout in (('U21', 0, 140, 'SU', 'CARRY_LO'), ('U20', 4, 75, 'CARRY_LO', 'CARRY')):
        c = {7: cin, 9: cout, 8: 'GND', 16: 'VCC'}
        for k in range(1, 5):
            c[A1[k]] = 'A_%d' % (base + k - 1)
            c[B1[k]] = 'BX_%d' % (base + k - 1)
            c[S1[k]] = 'SUM_%d' % (base + k - 1)
        ic(sc, '74xx:74LS283', ref, '74LS283', 140, y, 16, c)

    sc.text('Sum -> bus (enabled by /EO)', 190, 28, 2.0, bold=True)
    c = {1: 'VCC', 19: '~{EO}', 10: 'GND', 20: 'VCC'}
    for i in range(8):
        c[2 + i] = 'SUM_%d' % i
        c[18 - i] = 'BUS_%d' % i
    ic(sc, '8bit_computer:74LS245', 'U17', '74LS245', 215, 80, 20, c)

    sc.text('Sum LEDs (bit 7 ... bit 0)', 185, 182, 2.0, bold=True)
    led_bank(sc, 195, 197, [('D%d' % (74 + i), 'R%d' % (92 + i), 'SUM_%d' % (7 - i)) for i in range(8)], 'RED')

    # ---- flags
    sc.text('Flags register (CF, ZF) & zero detect', 265, 28, 2.0, bold=True)
    ic(sc, '74xx:74LS173', 'U19', '74LS173', 330, 75, 16,
       {1: 'GND', 2: 'GND', 7: 'CLK', 9: '~{FI}', 10: '~{FI}', 15: 'CLR', 8: 'GND', 16: 'VCC',
        14: 'CARRY', 13: 'ZERO', 12: 'GND', 11: 'GND', 3: 'CF', 4: 'ZF', 5: 'NC', 6: 'NC'})
    for i, (u, ins, out) in enumerate([(1, (2, 3), 1), (2, (5, 6), 4), (3, (8, 9), 10), (4, (11, 12), 13)]):
        gate(sc, '74LS02', 'U22', u, 280, 125 + i * 17.78,
             {ins[0]: 'SUM_%d' % (2 * i), ins[1]: 'SUM_%d' % (2 * i + 1), out: 'NZ_%d%d' % (2 * i, 2 * i + 1)})
    gate(sc, '74LS08', 'U23', 1, 325, 133, {1: 'NZ_01', 2: 'NZ_23', 3: 'Z_LO'})
    gate(sc, '74LS08', 'U23', 3, 325, 168, {9: 'NZ_45', 10: 'NZ_67', 8: 'Z_HI'})
    gate(sc, '74LS08', 'U23', 2, 370, 150, {4: 'Z_LO', 5: 'Z_HI', 6: 'ZERO'})
    sc.text('Flag LEDs', 370, 182, 1.5, bold=True)
    led_bank(sc, 375, 197, [('D34', 'R48', 'CF'), ('D35', 'R49', 'ZF')], 'GREEN')

    sc.text('IC power, unused gate tied off, decoupling', 30, 222, 2.0, bold=True)
    gate_power_and_spares(sc, '74LS86', 'U18', 40, 255, {1, 2, 3, 4})
    gate_power_and_spares(sc, '74LS86', 'U16', 80, 255, {1, 2, 3, 4})
    gate_power_and_spares(sc, '74LS02', 'U22', 120, 255, {1, 2, 3, 4})
    gate_power_and_spares(sc, '74LS08', 'U23', 160, 255, {1, 2, 3})
    decoupling(sc, ['C14', 'C15'], 230, 255)


# --------------------------------------------------------------------------
# 06 Memory address register + run/program address mux
# --------------------------------------------------------------------------
def mar(sc):
    sc.text('Address register (loaded from BUS_0..3 by /MI)', 200, 28, 2.0, bold=True)
    ic(sc, '74xx:74LS173', 'U34', '74LS173', 250, 75, 16,
       {1: 'GND', 2: 'GND', 7: 'CLK', 9: '~{MI}', 10: '~{MI}', 15: 'CLR', 8: 'GND', 16: 'VCC',
        14: 'BUS_0', 13: 'BUS_1', 12: 'BUS_2', 11: 'BUS_3', 3: 'MAR_0', 4: 'MAR_1', 5: 'MAR_2', 6: 'MAR_3'})

    sc.text('Address source mux: PROG=0 -> DIP switches, PROG=1 -> MAR', 90, 28, 2.0, bold=True)
    ic(sc, '74xx:74LS157', 'U33', '74LS157', 140, 80, 16,
       {1: 'PROG', 15: 'GND', 8: 'GND', 16: 'VCC',
        2: 'DIP_A0', 3: 'MAR_0', 4: 'A0', 5: 'DIP_A1', 6: 'MAR_1', 7: 'A1',
        11: 'DIP_A2', 10: 'MAR_2', 9: 'A2', 14: 'DIP_A3', 13: 'MAR_3', 12: 'A3'})

    sc.text('Manual address DIP switch (ON = 0)', 90, 140, 2.0, bold=True)
    sc.place('Switch:SW_DIP_x04', 'SW5', 'ADDR', 120, 165,
             {1: 'GND', 2: 'GND', 3: 'GND', 4: 'GND', 8: 'DIP_A3', 7: 'DIP_A2', 6: 'DIP_A1', 5: 'DIP_A0'},
             footprint='Button_Switch_THT:SW_DIP_SPSTx04_Slide_9.78x12.34mm_W7.62mm_P2.54mm',
             ref_off=(-2.54, -8.89), val_off=(-2.54, 8.89))

    sc.text('Run / program mode switch', 30, 140, 2.0, bold=True)
    sc.place('Switch:SW_SPDT', 'SW6', 'RUN/PROG', 45, 180, {2: 'GND', 1: 'PROG', 3: 'RUN_LED_K'},
             footprint=FP_SPDT, ref_off=(-2.54, -5.08), val_off=(-2.54, 5.08))
    for i, (r, d, col, a, k, label) in enumerate([('R63', 'D48', 'RED', 'PROG_LED_A', 'PROG', 'PROG'),
                                                   ('R64', 'D49', 'GREEN', 'RUN_LED_A', 'RUN_LED_K', 'RUN')]):
        x = 40 + i * 15.24
        sc.place('Device:R', r, '1k', x, 200, {1: 'VCC'}, footprint=FP_R)
        sc.place('Device:LED', d, col, x, 215, {1: k}, rot=90, footprint=FP_LED, field_angle=0,
                 ref_off=(2.54, 0), val_off=(4.826, 0), ref_just=None, val_just=None)
        sc.wire(sc.pin(r, 2)[:2], sc.pin(d, 2)[:2])

    sc.text('Address LEDs (A3 ... A0)', 200, 140, 2.0, bold=True)
    led_bank(sc, 210, 155, [('D%d' % (44 + i), 'R%d' % (59 + i), 'A%d' % (3 - i)) for i in range(4)], 'YELLOW')
    decoupling(sc, ['C18'], 330, 75)
    sc.text('Decoupling', 326, 58, 1.5, bold=True)


# --------------------------------------------------------------------------
# 07 RAM: 2x 74LS189 (16x4), data-in mux (run: bus / program: DIP), write logic
# --------------------------------------------------------------------------
def ram(sc):
    sc.paper = 'A2'
    R189 = '8bit_computer:74LS189'
    sc.text('Data-in mux: PROG=0 -> DIP switches, PROG=1 -> bus', 30, 28, 2.0, bold=True)
    sc.place('Switch:SW_DIP_x08', 'SW3', 'DATA', 35, 115,
             dict([(k, 'GND') for k in range(1, 9)] + [(17 - k, 'DIP_D%d' % (8 - k)) for k in range(1, 9)]),
             footprint='Button_Switch_THT:SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm',
             ref_off=(-2.54, -13.97), val_off=(-2.54, 13.97))
    I0, I1, Z = (2, 5, 11, 14), (3, 6, 10, 13), (4, 7, 9, 12)
    for ref, base, y in (('U26', 0, 75), ('U27', 4, 150)):
        c = {1: 'PROG', 15: 'GND', 8: 'GND', 16: 'VCC'}
        for k in range(4):
            c[I0[k]] = 'DIP_D%d' % (base + k)
            c[I1[k]] = 'BUS_%d' % (base + k)
            c[Z[k]] = 'RD_%d' % (base + k)
        ic(sc, '74xx:74LS157', ref, '74LS157', 100, y, 16, c)

    sc.text('16 x 8 RAM (U24 bits 0-3, U25 bits 4-7)', 160, 28, 2.0, bold=True)
    for ref, base, y in (('U24', 0, 75), ('U25', 4, 150)):
        c = {1: 'A0', 15: 'A1', 14: 'A2', 13: 'A3', 2: 'GND', 3: 'RAM_WE_N', 8: 'GND', 16: 'VCC'}
        for k, (d, q) in enumerate(((4, 5), (6, 7), (10, 9), (12, 11))):
            c[d] = 'RD_%d' % (base + k)
            c[q] = 'RQN_%d' % (base + k)
        ic(sc, R189, ref, '74LS189', 190, y, 16, c)

    sc.text('Output inverters (74189 outputs are inverted)', 240, 28, 2.0, bold=True)
    for n in range(8):
        ref, unit = ('U28', n + 1) if n < 6 else ('U29', n - 5)
        ins, out = GATES['74LS04']['units'][unit]
        gate(sc, '74LS04', ref, unit, 265, 50 + n * 17.78, {ins[0]: 'RQN_%d' % n, out: 'RAM_%d' % n})

    sc.text('RAM -> bus (enabled by /RO)', 320, 28, 2.0, bold=True)
    c = {1: 'VCC', 19: '~{RO}', 10: 'GND', 20: 'VCC'}
    for k in range(8):
        c[2 + k] = 'RAM_%d' % k
        c[18 - k] = 'BUS_%d' % k
    ic(sc, '8bit_computer:74LS245', 'U30', '74LS245', 345, 100, 20, c)

    sc.text('RAM contents LEDs (bit 7 ... bit 0)', 400, 28, 2.0, bold=True)
    led_bank(sc, 405, 50, [('D%d' % (36 + k), 'R%d' % (50 + k), 'RAM_%d' % (7 - k)) for k in range(8)], 'RED')

    # ---- write enable: run mode = /(CLK edge . RI), program mode = push button
    sc.text('Write enable: PROG=1 -> CLK edge AND RI, PROG=0 -> WRITE button', 30, 215, 2.0, bold=True)
    passive(sc, 'Device:C', 'C7', '0.01uF', 40, 245, 'CLK', 'CLK_EDGE')
    passive(sc, 'Device:R', 'R58', '1k', 55, 260, 'CLK_EDGE', 'GND')
    gate(sc, '74LS00', 'U31', 1, 95, 245, {1: 'CLK_EDGE', 2: 'RI', 3: 'RUN_WE_N'})
    sc.place('Switch:SW_Push', 'SW4', 'WRITE', 100, 280, {1: 'PROG_WE_N', 2: 'GND'}, footprint=FP_PUSH,
             ref_off=(-2.54, -3.81), val_off=(-2.54, 3.81))
    ic(sc, '74xx:74LS157', 'U32', '74LS157', 170, 260, 16,
       {1: 'PROG', 15: 'GND', 8: 'GND', 16: 'VCC', 5: 'PROG_WE_N', 6: 'RUN_WE_N', 7: 'RAM_WE_N',
        2: 'GND', 3: 'GND', 4: 'NC', 11: 'GND', 10: 'GND', 9: 'NC', 14: 'GND', 13: 'GND', 12: 'NC'})

    sc.text('IC power, unused gates tied off, decoupling', 240, 215, 2.0, bold=True)
    gate_power_and_spares(sc, '74LS04', 'U28', 245, 260, {1, 2, 3, 4, 5, 6})
    gate_power_and_spares(sc, '74LS04', 'U29', 300, 260, {1, 2})
    gate_power_and_spares(sc, '74LS00', 'U31', 380, 260, {1})
    decoupling(sc, ['C16', 'C17'], 460, 250)


# --------------------------------------------------------------------------
# 08 Program counter: 74LS161 + 74LS245 (B->A onto BUS_0..3)
# --------------------------------------------------------------------------
def program_counter(sc):
    sc.text('4-bit counter (count: CE, load: /J, reset: /CLR)', 130, 28, 2.0, bold=True)
    ic(sc, '74xx:74LS161', 'U35', '74LS161', 170, 80, 16,
       {1: '~{CLR}', 2: 'CLK', 7: 'CE', 10: 'CE', 9: '~{J}', 3: 'BUS_0', 4: 'BUS_1', 5: 'BUS_2', 6: 'BUS_3',
        14: 'PC_0', 13: 'PC_1', 12: 'PC_2', 11: 'PC_3', 15: 'NC', 8: 'GND', 16: 'VCC'})
    sc.text('Counter -> bus (B->A, enabled by /CO)', 30, 28, 2.0, bold=True)
    c = {1: 'GND', 19: '~{CO}', 10: 'GND', 20: 'VCC'}
    for k in range(4):                      # channel 4+k carries bit 3-k (as drawn)
        c[14 - k] = 'PC_%d' % (3 - k)       # B4..B7
        c[6 + k] = 'BUS_%d' % (3 - k)       # A4..A7
    for p in (2, 3, 4, 5, 18, 17, 16, 15):  # channels 0..3 unused
        c[p] = 'NC'
    ic(sc, '8bit_computer:74LS245', 'U36', '74LS245', 75, 80, 20, c)
    sc.text('Counter LEDs (bit 3 ... bit 0)', 230, 28, 2.0, bold=True)
    led_bank(sc, 240, 55, [('D%d' % (82 + k), 'R%d' % (100 + k), 'PC_%d' % (3 - k)) for k in range(4)], 'GREEN')
    decoupling(sc, ['C19'], 330, 75)
    sc.text('Decoupling', 326, 58, 1.5, bold=True)
