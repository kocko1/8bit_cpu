"""Tiny KiCad 10 schematic writer used to generate the 8bit_computer project.

All UUIDs are derived deterministically (uuid5) from stable keys so that the
files can be regenerated without breaking schematic<->PCB links.
"""
import math
import uuid as _uuid
from sexp import Sym as S, dump, get_symbol, pins as lib_pins

PROJECT = '8bit_computer'
NS = _uuid.UUID('6f1c2d3e-8b17-4c2a-9a55-0b1e8b17c0de')
VERSION = 20260306
GRID = 1.27


def uid(*key):
    return str(_uuid.uuid5(NS, '/'.join(str(k) for k in key)))


def snap(v):
    return round(round(v / GRID) * GRID, 4)


def font(size=1.27, justify=None, hide=False, bold=False):
    f = [S('font'), [S('size'), size, size]]
    if bold:
        f.append([S('bold'), S('yes')])
    e = [S('effects'), f]
    if justify:
        e.append([S('justify')] + [S(j) for j in justify.split()])
    if hide:
        e.append([S('hide'), S('yes')])
    return e


DIRV = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}  # screen vectors for CCW angles


class Schematic:
    def __init__(self, name, title, paper='A3', root_uuid=None, sheet_path=None, page=None):
        self.name = name
        self.uuid = uid('file', name)
        self.paper = paper
        self.title = title
        self.items = []
        self.libs = {}
        self.parts = {}
        self.root_uuid = root_uuid or self.uuid
        # instance path used by symbols placed on this sheet
        self.path = '/' + self.root_uuid + ('/' + sheet_path if sheet_path else '')
        self.pwr_n = 0
        self.page = page

    # ---------------------------------------------------------------- symbols
    def _lib(self, lib_id):
        if lib_id not in self.libs:
            self.libs[lib_id] = get_symbol(lib_id)
            self.libs[lib_id + '#pins'] = lib_pins(lib_id)
        return self.libs[lib_id + '#pins']

    def symbol(self, lib_id, ref, value, x, y, rot=0, unit=1, footprint='', datasheet='',
               ref_off=None, val_off=None, hide_value=False, in_bom=True, on_board=True,
               mirror=None, fields=None, val_just='left', ref_just='left', field_angle=None):
        x, y = snap(x), snap(y)
        pins = self._lib(lib_id)
        key = (ref, unit)
        u = uid(self.name, 'sym', ref, unit)
        rx, ry = ref_off if ref_off else (2.54, -1.27)
        vx, vy = val_off if val_off else (2.54, 1.27)
        fa = field_angle if field_angle is not None else (90 if rot in (90, 270) else 0)
        props = [
            [S('property'), 'Reference', ref, [S('at'), x + rx, y + ry, fa], font(justify=ref_just, hide=ref.startswith('#'))],
            [S('property'), 'Value', value, [S('at'), x + vx, y + vy, fa], font(justify=val_just, hide=hide_value)],
            [S('property'), 'Footprint', footprint, [S('at'), x, y, 0], font(hide=True)],
            [S('property'), 'Datasheet', datasheet, [S('at'), x, y, 0], font(hide=True)],
            [S('property'), 'Description', '', [S('at'), x, y, 0], font(hide=True)],
        ]
        for k, v in (fields or {}).items():
            props.append([S('property'), k, v, [S('at'), x, y, 0], font(hide=True)])
        pin_items = []
        for num, lst in pins.items():
            for p in lst:
                if p[0] in (0, unit):
                    pin_items.append([S('pin'), num, [S('uuid'), uid(self.name, 'pin', ref, unit, num)]])
                    break
        e = [S('symbol'), [S('lib_id'), lib_id], [S('at'), x, y, rot]]
        if mirror:
            e.append([S('mirror'), S(mirror)])
        e += [[S('unit'), unit], [S('exclude_from_sim'), S('no')],
              [S('in_bom'), S('yes' if in_bom else 'no')], [S('on_board'), S('yes' if on_board else 'no')],
              [S('dnp'), S('no')], [S('uuid'), u]] + props + pin_items + [
            [S('instances'), [S('project'), PROJECT,
                              [S('path'), self.path, [S('reference'), ref], [S('unit'), unit]]]]]
        self.items.append(e)
        self.parts[key] = (lib_id, x, y, rot, unit)
        return key

    def pin(self, ref, num, unit=1):
        """(x, y, outward_angle) of a placed symbol pin's connection point."""
        lib_id, X, Y, rot, u = self.parts[(ref, unit)]
        cands = [p for p in self.libs[lib_id + '#pins'][str(num)] if p[0] in (0, unit)]
        _, px, py, ang, *_ = cands[0]
        sx, sy = px, -py
        c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
        dx, dy = sx * c + sy * s, -sx * s + sy * c
        out = int((ang + rot + 180) % 360)
        return snap(X + dx), snap(Y + dy), out

    # ------------------------------------------------------------- primitives
    def wire(self, *pts):
        pts = [(snap(a), snap(b)) for a, b in pts]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if (x1, y1) == (x2, y2):
                continue
            self.items.append([S('wire'), [S('pts'), [S('xy'), x1, y1], [S('xy'), x2, y2]],
                               [S('stroke'), [S('width'), 0], [S('type'), S('default')]],
                               [S('uuid'), uid(self.name, 'wire', x1, y1, x2, y2)]])

    def junction(self, x, y):
        self.items.append([S('junction'), [S('at'), snap(x), snap(y)], [S('diameter'), 0],
                           [S('color'), 0, 0, 0, 0], [S('uuid'), uid(self.name, 'junc', x, y)]])

    def no_connect(self, x, y):
        self.items.append([S('no_connect'), [S('at'), snap(x), snap(y)],
                           [S('uuid'), uid(self.name, 'nc', x, y)]])

    def label(self, net, x, y, angle=0, kind='label', shape='input'):
        just = {0: 'left bottom', 90: 'left bottom', 180: 'right bottom', 270: 'right bottom'}[angle]
        x, y = snap(x), snap(y)
        e = [S(kind), net]
        if kind != 'label':
            e.append([S('shape'), S(shape)])
            just = {0: 'left', 90: 'left', 180: 'right', 270: 'right'}[angle]
        e += [[S('at'), x, y, angle], [S('fields_autoplaced'), S('yes')], font(justify=just),
              [S('uuid'), uid(self.name, kind, net, x, y)]]
        if kind == 'global_label':
            e.insert(-1, [S('property'), 'Intersheetrefs', '${INTERSHEET_REFS}',
                          [S('at'), x, y, 0], font(hide=True)])
        self.items.append(e)

    def power(self, net, x, y, rot=0, toward=None):
        lib_id = 'power:PWR_FLAG' if net == 'PWR_FLAG' else 'power:' + net
        self.pwr_n += 1
        ref = ('#FLG' if net == 'PWR_FLAG' else '#PWR') + '%03d' % self.pwr_n
        if toward in (0, 180):
            # horizontal: put the value text just beyond the symbol body
            d = 1 if toward == 0 else -1
            self.symbol(lib_id, ref, net, x, y, rot=rot, ref_off=(0, -3.81),
                        val_off=(d * 4.445, 0.635), val_just='left' if d > 0 else 'right', hide_value=True)
            return ref
        down = (net == 'GND') != (rot == 180)
        self.symbol(lib_id, ref, net, x, y, rot=rot, ref_off=(0, -3.81),
                    val_off=(0, 5.08 if down else -3.81), val_just=None)
        return ref

    def text(self, s, x, y, size=1.27, bold=False):
        self.items.append([S('text'), s, [S('exclude_from_sim'), S('no')], [S('at'), snap(x), snap(y), 0],
                           font(size, justify='left bottom', bold=bold), [S('uuid'), uid(self.name, 'text', s, x, y)]])

    def rect(self, x1, y1, x2, y2):
        self.items.append([S('rectangle'), [S('start'), x1, y1], [S('end'), x2, y2],
                           [S('stroke'), [S('width'), 0], [S('type'), S('dash')]],
                           [S('fill'), [S('type'), S('none')]], [S('uuid'), uid(self.name, 'rect', x1, y1)]])

    # ------------------------------------------------------------ high level
    def connect(self, ref, num, net, unit=1, stub=2.54, kind='label', shape='input'):
        """Stub wire outward from a pin, then a net label / power symbol at its end."""
        x, y, ang = self.pin(ref, num, unit)
        dx, dy = DIRV[ang]
        ex, ey = x + dx * stub, y + dy * stub
        self.wire((x, y), (ex, ey))
        if net in ('GND', 'VCC'):
            # orient the power symbol so its body continues along the stub direction
            body = {'GND': 270, 'VCC': 90}[net]          # natural body direction (CCW angle)
            rot = (ang - body) % 360
            if net == 'GND' and ang == 90:
                rot = 180
            if net == 'VCC' and ang == 270:
                rot = 180
            self.power(net, ex, ey, rot, toward=ang)
        elif net == 'NC':
            self.items.pop()
            self.no_connect(x, y)
        elif net in getattr(self, 'iface', {}):
            self.label(net, ex, ey, ang, kind='hierarchical_label', shape=self.iface[net])
        else:
            self.label(net, ex, ey, ang, kind=kind, shape=shape)
        return ex, ey

    def place(self, lib_id, ref, value, x, y, conns, unit=1, rot=0, footprint='', **kw):
        """Place a symbol (unit) and hook each listed pin to a net via connect()."""
        self.symbol(lib_id, ref, value, x, y, rot=rot, unit=unit, footprint=footprint, **kw)
        for num, net in conns.items():
            self.connect(ref, num, net, unit=unit)
        return (ref, unit)

    def sheet(self, name, file, x, y, w, pins_left, pins_right, page):
        """Hierarchical sheet block. pins_*: list of (name, type)."""
        n = max(len(pins_left), len(pins_right))
        h = snap(n * 2.54 + 5.08)
        x, y, w = snap(x), snap(y), snap(w)
        su = uid('sheet', file)
        e = [S('sheet'), [S('at'), x, y], [S('size'), w, h], [S('exclude_from_sim'), S('no')],
             [S('in_bom'), S('yes')], [S('on_board'), S('yes')], [S('dnp'), S('no')],
             [S('fields_autoplaced'), S('yes')],
             [S('stroke'), [S('width'), 0.1524], [S('type'), S('solid')]],
             [S('fill'), [S('color'), 0, 0, 0, 0.0]], [S('uuid'), su],
             [S('property'), 'Sheetname', name, [S('at'), x, y - 0.7116, 0], font(justify='left bottom')],
             [S('property'), 'Sheetfile', file, [S('at'), x, y + h + 0.5884, 0], font(justify='left top')]]
        ends = []
        for side, plist in (('L', pins_left), ('R', pins_right)):
            for i, (pn, pt) in enumerate(plist):
                py = y + 5.08 + i * 2.54
                px = x if side == 'L' else x + w
                e.append([S('pin'), pn, S(pt), [S('at'), px, py, 180 if side == 'L' else 0],
                          [S('uuid'), uid('sheetpin', file, pn)],
                          font(justify='left' if side == 'L' else 'right')])
                ends.append((pn, px, py, 180 if side == 'L' else 0))
        e.append([S('instances'), [S('project'), PROJECT,
                                   [S('path'), '/' + self.root_uuid, [S('page'), str(page)]]]])
        self.items.append(e)
        return su, ends, h

    # ----------------------------------------------------------------- output
    def render(self):
        libs = [v for k, v in self.libs.items() if not k.endswith('#pins')]
        doc = [S('kicad_sch'), [S('version'), VERSION], [S('generator'), 'eeschema'],
               [S('generator_version'), '10.0'], [S('uuid'), self.uuid], [S('paper'), self.paper],
               [S('title_block'), [S('title'), self.title], [S('date'), '2026-11-30'], [S('rev'), '1.0'],
                [S('company'), '8-bit breadboard computer (PCB port)']],
               [S('lib_symbols')] + libs] + self.items
        if self.page is not None:
            doc.append([S('sheet_instances'), [S('path'), '/', [S('page'), str(self.page)]]])
        doc.append([S('embedded_fonts'), S('no')])
        return dump(doc) + '\n'

    def save(self, path):
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(self.render())
