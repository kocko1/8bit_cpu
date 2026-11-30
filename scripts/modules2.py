"""Modules 09 (output register) and 10 (control logic)."""
from modules import (GATES, FP_DIP, FP_R, FP_LED, FP_PUSH, FP_SPDT, gate, gate_power_and_spares,
                     passive, decoupling, led_bank, ic)


def led_low(sc, d, r, x, y, net, color):
    """Active-low indicator: VCC -> R -> LED -> net (lights when net is low)."""
    sc.place('Device:R', r, '220', x, y, {1: 'VCC'}, footprint=FP_R)
    sc.place('Device:LED', d, color, x, y + 15.24, {1: net}, rot=90, footprint=FP_LED, field_angle=0,
             ref_off=(2.54, 0), val_off=(4.826, 0), ref_just=None, val_just=None)
    sc.wire(sc.pin(r, 2)[:2], sc.pin(d, 2)[:2])


# --------------------------------------------------------------------------
# 09 Output register: 74LS273 latch -> 28C16 decoder ROM -> 4x 7-seg (multiplexed)
# --------------------------------------------------------------------------
SEG_PINS = {'A': 7, 'B': 6, 'C': 4, 'D': 2, 'E': 1, 'F': 9, 'G': 10, 'DP': 5}


def output_register(sc):
    sc.paper = 'A2'
    T = 'Timer:LM555xN'
    sc.text('Display multiplex clock', 30, 28, 2.0, bold=True)
    ic(sc, T, 'U39', 'LM555', 70, 70, 8, {1: 'GND', 8: 'VCC', 4: 'VCC', 2: 'MUX_TH', 6: 'MUX_TH',
                                          7: 'MUX_DIS', 5: 'MUX_CV', 3: 'MUX_CLK'})
    passive(sc, 'Device:R', 'R65', '1k', 35, 45, 'VCC', 'MUX_DIS')
    passive(sc, 'Device:R', 'R66', '100k', 35, 80, 'MUX_DIS', 'MUX_TH')
    passive(sc, 'Device:C', 'C9', '0.01uF', 50, 105, 'MUX_TH', 'GND')
    passive(sc, 'Device:C', 'C8', '0.01uF', 85, 105, 'MUX_CV', 'GND')

    sc.text('2-bit digit counter (74LS76) and digit decoder (74LS139)', 120, 28, 2.0, bold=True)
    jk = '74xx:74LS76'
    fp16 = FP_DIP[16]
    sc.place(jk, 'U37', '74LS76', 135, 60, {1: 'MUX_CLK', 4: 'VCC', 16: 'VCC', 2: 'VCC', 3: 'VCC',
                                             15: 'NC', 14: 'DIG_A0'}, unit=1, footprint=fp16,
             ref_off=(2.54, -11.43), val_off=(2.54, 11.43))
    sc.place(jk, 'U37', '74LS76', 185, 60, {6: 'DIG_A0', 9: 'VCC', 12: 'VCC', 7: 'VCC', 8: 'VCC',
                                             11: 'NC', 10: 'DIG_A1'}, unit=2, footprint=fp16,
             ref_off=(2.54, -11.43), val_off=(2.54, 11.43))
    sc.place('74xx:74LS139', 'U38', '74LS139', 160, 110,
             {1: 'GND', 2: 'DIG_A0', 3: 'DIG_A1', 4: 'DIG0_CC', 5: 'DIG1_CC', 6: 'DIG2_CC', 7: 'DIG3_CC'},
             unit=1, footprint=fp16, ref_off=(0, -8.89), val_off=(0, 8.89), val_just=None)

    sc.text('Output latch (loaded by OI AND CLK)', 30, 140, 2.0, bold=True)
    gate(sc, '74LS08', 'U46', 1, 45, 165, {1: 'OI', 2: 'CLK', 3: 'OUT_CLK'})
    c = {1: '~{CLR}', 11: 'OUT_CLK', 10: 'GND', 20: 'VCC'}
    dp = {0: 3, 1: 4, 2: 7, 3: 8, 4: 13, 5: 14, 6: 17, 7: 18}
    qp = {0: 2, 1: 5, 2: 6, 3: 9, 4: 12, 5: 15, 6: 16, 7: 19}
    for k in range(8):
        c[dp[k]] = 'BUS_%d' % k
        c[qp[k]] = 'OUT_%d' % k
    ic(sc, '74xx:74LS273', 'U44', '74LS273', 105, 185, 20, c)

    sc.text('Decoder EEPROM (A8/A9 digit, A10 signed mode)', 150, 140, 2.0, bold=True)
    c = {18: 'GND', 20: 'GND', 21: 'VCC', 24: 'VCC', 12: 'GND', 23: 'DIG_A0', 22: 'DIG_A1', 19: 'SIGNED'}
    for k, p in enumerate((8, 7, 6, 5, 4, 3, 2, 1)):
        c[p] = 'OUT_%d' % k
    for p, s in zip((9, 10, 11, 13, 14, 15, 16, 17), ('G', 'F', 'E', 'D', 'C', 'B', 'A', 'DP')):
        c[p] = 'SEG_' + s
    ic(sc, '8bit_computer:28C16', 'U45', '28C16', 200, 190, 24, c)
    sc.place('Switch:SW_SPDT', 'SW7', 'SIGNED', 160, 245, {1: 'VCC', 2: 'SIGNED', 3: 'NC'},
             footprint=FP_SPDT, ref_off=(-2.54, -5.08), val_off=(-2.54, 5.08))
    passive(sc, 'Device:R', 'R104', '10k', 175, 260, 'SIGNED', 'GND')

    sc.text('4-digit display (U40 sign ... U43 ones), common cathode', 260, 140, 2.0, bold=True)
    for k, ref in enumerate(('U40', 'U41', 'U42', 'U43')):
        conns = {p: 'SEG_' + s for s, p in SEG_PINS.items()}
        cc = 'DIG%d_CC' % (3 - k)
        conns[3] = cc
        conns[8] = cc
        sc.place('Display_Character:KCSC02-105', ref, '7SEG_CC', 285 + k * 45, 185, conns,
                 footprint='Display_7Segment:KCSC02-105', ref_off=(-2.54, -15.24), val_off=(-2.54, 15.24))

    sc.text('IC power, unused sections tied off, decoupling', 260, 230, 2.0, bold=True)
    gate_power_and_spares(sc, '74LS08', 'U46', 265, 270, {1})
    sc.place(jk, 'U37', '74LS76', 340, 265, {5: 'VCC', 13: 'GND'}, unit=3, footprint=fp16,
             ref_off=(2.54, -1.27), val_off=(2.54, 1.27))
    sc.place('74xx:74LS139', 'U38', '74LS139', 370, 265, {16: 'VCC', 8: 'GND'}, unit=3, footprint=fp16,
             ref_off=(2.54, -1.27), val_off=(2.54, 1.27))
    sc.place('74xx:74LS139', 'U38', '74LS139', 410, 265,
             {15: 'VCC', 14: 'GND', 13: 'GND', 12: 'NC', 11: 'NC', 10: 'NC', 9: 'NC'}, unit=2, footprint=fp16,
             ref_off=(0, -8.89), val_off=(0, 8.89), val_just=None)
    decoupling(sc, ['C20', 'C21'], 450, 260)


# --------------------------------------------------------------------------
# 10 Control logic: step counter, step decoder, reset, 2x 28C16 microcode ROM
# --------------------------------------------------------------------------
def control_logic(sc):
    sc.paper = 'A2'
    sc.text('Microstep counter (clocked on /CLK)', 30, 28, 2.0, bold=True)
    ic(sc, '74xx:74LS161', 'U48', '74LS161', 60, 75, 16,
       {1: 'STEP_MR_N', 2: '~{CLK}', 7: 'VCC', 10: 'VCC', 9: 'VCC', 3: 'NC', 4: 'NC', 5: 'NC', 6: 'NC',
        14: 'T_Q0', 13: 'T_Q1', 12: 'T_Q2', 11: 'NC', 15: 'NC', 8: 'GND', 16: 'VCC'})
    sc.text('Step count (red)', 30, 115, 1.5, bold=True)
    led_bank(sc, 35, 130, [('D51', 'R72', 'T_Q2'), ('D54', 'R73', 'T_Q1'), ('D57', 'R74', 'T_Q0')], 'RED')

    sc.text('Step decoder (green = T0..T5, active low)', 110, 28, 2.0, bold=True)
    ic(sc, '74xx:74LS138', 'U50', '74LS138', 135, 75, 16,
       {1: 'T_Q0', 2: 'T_Q1', 3: 'T_Q2', 4: 'GND', 5: 'GND', 6: 'VCC', 15: 'T0_N', 14: 'T1_N', 13: 'T2_N',
        12: 'T3_N', 11: 'T4_N', 10: 'T5_N', 9: 'NC', 7: 'NC', 8: 'GND', 16: 'VCC'})
    for k, (d, r) in enumerate((('D50', 'R67'), ('D52', 'R68'), ('D53', 'R69'), ('D55', 'R70'),
                                ('D56', 'R71'), ('D87', 'R106'))):
        led_low(sc, d, r, 110 + k * 10.16, 120, 'T%d_N' % k, 'GREEN')

    sc.text('Reset and step-counter reset (after T4)', 30, 170, 2.0, bold=True)
    sc.place('Switch:SW_Push', 'SW8', 'RESET', 45, 190, {1: 'VCC', 2: 'RESET'}, footprint=FP_PUSH,
             ref_off=(-2.54, -3.81), val_off=(-2.54, 3.81))
    passive(sc, 'Device:R', 'R75', '1k', 45, 210, 'RESET', 'GND')
    gate(sc, '74LS00', 'U51', 3, 90, 190, {9: 'RESET', 10: 'RESET', 8: '~{CLR}'})
    gate(sc, '74LS00', 'U51', 4, 130, 190, {12: '~{CLR}', 13: '~{CLR}', 11: 'CLR'})
    gate(sc, '74LS00', 'U51', 2, 90, 220, {4: '~{CLR}', 5: 'T5_N', 6: 'STEP_RST'})
    gate(sc, '74LS00', 'U51', 1, 130, 220, {1: 'STEP_RST', 2: 'STEP_RST', 3: 'STEP_MR_N'})

    # ---- microcode ROMs
    sc.text('Microcode EEPROMs', 190, 28, 2.0, bold=True)
    sc.text('A0-2 step, A3-6 opcode, A7 ROM select, A8 CF, A9 ZF', 190, 34, 1.5)
    hi = ['HLT', 'CW_MI', 'RI', 'CW_RO', 'CW_IO', 'CW_II', 'CW_AI', 'CW_AO']     # D7..D0
    lo = ['CW_EO', 'SU', 'CW_BI', 'OI', 'CE', 'CW_CO', 'CW_J', 'CW_FI']
    for ref, sel, outs, y in (('U47', 'GND', hi, 80), ('U52', 'VCC', lo, 170)):
        c = {8: 'T_Q0', 7: 'T_Q1', 6: 'T_Q2', 5: 'IR_4', 4: 'IR_5', 3: 'IR_6', 2: 'IR_7', 1: sel,
             23: 'CF', 22: 'ZF', 19: 'GND', 18: 'GND', 20: 'GND', 21: 'VCC', 24: 'VCC', 12: 'GND'}
        for p, net in zip((17, 16, 15, 14, 13, 11, 10, 9), outs):
            c[p] = net
        ic(sc, '8bit_computer:28C16', ref, '28C16', 230, y, 24, c)

    sc.text('Active-low control outputs', 290, 28, 2.0, bold=True)
    inv = [('U49', 1, 'CW_MI', '~{MI}'), ('U49', 2, 'CW_RO', '~{RO}'), ('U49', 3, 'CW_IO', '~{IO}'),
           ('U49', 6, 'CW_II', '~{II}'), ('U49', 5, 'CW_AI', '~{AI}'), ('U49', 4, 'CW_AO', '~{AO}'),
           ('U53', 1, 'CW_EO', '~{EO}'), ('U53', 2, 'CW_BI', '~{BI}'), ('U53', 6, 'CW_CO', '~{CO}'),
           ('U53', 5, 'CW_J', '~{J}'), ('U53', 3, 'CW_FI', '~{FI}')]
    for k, (ref, unit, a, b) in enumerate(inv):
        ins, out = GATES['74LS04']['units'][unit]
        gate(sc, '74LS04', ref, unit, 310, 50 + k * 17.78, {ins[0]: a, out: b})

    sc.text('Control word LEDs (blue): HLT MI RI RO IO II AI AO | EO SU BI OI CE CO J FI', 30, 265, 2.0, bold=True)
    items = [('D%d' % (58 + k), 'R%d' % (76 + k), net) for k, net in enumerate(hi + lo)]
    led_bank(sc, 40, 285, items, 'BLUE')

    sc.text('IC power, unused gate tied off, decoupling', 380, 28, 2.0, bold=True)
    gate_power_and_spares(sc, '74LS04', 'U49', 390, 60, {1, 2, 3, 4, 5, 6})
    gate_power_and_spares(sc, '74LS04', 'U53', 390, 110, {1, 2, 3, 5, 6})
    gate_power_and_spares(sc, '74LS00', 'U51', 390, 160, {1, 2, 3, 4})
    decoupling(sc, ['C22', 'C23'], 450, 60)
