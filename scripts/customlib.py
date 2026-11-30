"""Project symbol library (8bit_computer.kicad_sym) for parts missing from the KiCad libraries:
74LS189 (16x4 RAM) and 28C16 (2K x 8 parallel EEPROM)."""
import os
from sexp import Sym as S, dump

LIBNAME = '8bit_computer'
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _font():
    return [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]


def _prop(k, v, x, y, hide=False):
    e = [S('property'), k, v, [S('at'), x, y, 0], _font()]
    if hide:
        e[-1] = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]], [S('hide'), S('yes')]]
    return e


def _pin(etype, shape, x, y, ang, name, num):
    return [S('pin'), S(etype), S(shape), [S('at'), x, y, ang], [S('length'), 2.54],
            [S('name'), name, _font()], [S('number'), num, _font()]]


def dip_symbol(name, left, right, vcc, gnd, desc, fp):
    """left/right: list of (pin number, name, electrical type, shape) top->bottom; None = gap."""
    rows = max(len(left), len(right))
    top = 2.54 * ((rows + 1) // 2)
    half_w = 10.16
    pins = []
    for side, lst in ((-1, left), (1, right)):
        for i, p in enumerate(lst):
            if p is None:
                continue
            num, pname, et, shape = p
            y = round(top - 2.54 - i * 2.54, 2)
            pins.append(_pin(et, shape, side * (half_w + 2.54), y, 0 if side < 0 else 180, pname, str(num)))
    bot = round(top - 2.54 * (rows + 1), 2)
    pins.append(_pin('power_in', 'line', 0, top + 2.54, 270, 'VCC', str(vcc)))
    pins.append(_pin('power_in', 'line', 0, bot - 2.54, 90, 'GND', str(gnd)))
    return [S('symbol'), name, [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes')],
            [S('on_board'), S('yes')],
            _prop('Reference', 'U', 2.54, top + 3.81), _prop('Value', name, 2.54, bot - 3.81),
            _prop('Footprint', fp, 0, 0, True), _prop('Datasheet', '', 0, 0, True),
            _prop('Description', desc, 0, 0, True),
            [S('symbol'), name + '_0_1',
             [S('rectangle'), [S('start'), -half_w, top], [S('end'), half_w, bot],
              [S('stroke'), [S('width'), 0.254], [S('type'), S('default')]],
              [S('fill'), [S('type'), S('background')]]]],
            [S('symbol'), name + '_1_1'] + pins,
            [S('embedded_fonts'), S('no')]]


def i(num, name):
    return (num, name, 'input', 'line')


def build():
    ram = dip_symbol(
        '74LS189',
        [i(1, 'A0'), i(15, 'A1'), i(14, 'A2'), i(13, 'A3'), None,
         i(4, 'D1'), i(6, 'D2'), i(10, 'D3'), i(12, 'D4'), None,
         (2, '~{CS}', 'input', 'inverted'), (3, '~{WE}', 'input', 'inverted')],
        [None, None, None, None, None,
         (5, '~{Q1}', 'tri_state', 'line'), (7, '~{Q2}', 'tri_state', 'line'),
         (9, '~{Q3}', 'tri_state', 'line'), (11, '~{Q4}', 'tri_state', 'line')],
        16, 8, '64-bit (16 x 4) static RAM, inverted tri-state outputs', 'Package_DIP:DIP-16_W7.62mm')
    eep = dip_symbol(
        '28C16',
        [i(8, 'A0'), i(7, 'A1'), i(6, 'A2'), i(5, 'A3'), i(4, 'A4'), i(3, 'A5'), i(2, 'A6'), i(1, 'A7'),
         i(23, 'A8'), i(22, 'A9'), i(19, 'A10'), None,
         (18, '~{CE}', 'input', 'line'), (20, '~{OE}', 'input', 'line'), (21, '~{WE}', 'input', 'line')],
        [(9, 'D0', 'tri_state', 'line'), (10, 'D1', 'tri_state', 'line'), (11, 'D2', 'tri_state', 'line'),
         (13, 'D3', 'tri_state', 'line'), (14, 'D4', 'tri_state', 'line'), (15, 'D5', 'tri_state', 'line'),
         (16, 'D6', 'tri_state', 'line'), (17, 'D7', 'tri_state', 'line')],
        24, 12, '16K (2K x 8) parallel EEPROM', 'Package_DIP:DIP-24_W15.24mm')
    # 74LS245 copied from 74xx with the A/B port pins typed bidirectional (what they physically are)
    # instead of tri_state, so fixed-direction use (inputs from gates/GND) does not raise false ERC warnings.
    from sexp import get_symbol
    t245 = get_symbol('74xx:74LS245')
    t245[1] = '74LS245'

    def retype(e):
        for x in e:
            if isinstance(x, list):
                if x and x[0] == 'pin' and x[1] == 'tri_state':
                    x[1] = S('bidirectional')
                retype(x)
    retype(t245)
    for x in t245:
        if isinstance(x, list) and x[0] == 'symbol':
            x[1] = x[1].replace('74xx:', '')
    lib = [S('kicad_symbol_lib'), [S('version'), 20251024], [S('generator'), 'kicad_symbol_editor'],
           [S('generator_version'), '10.0'], ram, eep, t245]
    with open(os.path.join(OUT, LIBNAME + '.kicad_sym'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(dump(lib) + '\n')
    with open(os.path.join(OUT, 'sym-lib-table'), 'w', newline='\n') as f:
        f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")'
                '(options "")(descr "Project-specific symbols"))\n)\n' % (LIBNAME, LIBNAME))
