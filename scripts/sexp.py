"""Minimal S-expression reader/writer + KiCad symbol library helpers."""
import re, os

LIBDIR = os.environ.get('KICAD_SYMBOL_DIR') or os.path.expandvars(
    r'%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\symbols')
BS = chr(92)
_tok = re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)')
_unesc = re.compile(r'\\(.)')


class Sym(str):
    """Bare (unquoted) S-expression token."""


def parse(text):
    pos, stack, cur = 0, [], []
    n = len(text)
    while pos < n:
        m = _tok.match(text, pos)
        if not m:
            break
        t = m.group(1)
        pos = m.end()
        if t == '(':
            stack.append(cur)
            cur = []
        elif t == ')':
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif t.startswith('"'):
            cur.append(_unesc.sub(r'\1', t[1:-1]))
        else:
            cur.append(Sym(t))
    return cur[0]


def q(s):
    return '"' + s.replace(BS, BS + BS).replace('"', BS + '"') + '"'


def _atom(x):
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, bool):
        return 'yes' if x else 'no'
    if isinstance(x, (int, float)):
        s = ('%.4f' % x).rstrip('0').rstrip('.')
        return '0' if s in ('-0', '') else s
    return q(x)


def dump(e, ind=0):
    if not isinstance(e, list):
        return '\t' * ind + _atom(e)
    if all(not isinstance(x, list) for x in e):
        return '\t' * ind + '(' + ' '.join(_atom(x) for x in e) + ')'
    head, i = [], 0
    while i < len(e) and not isinstance(e[i], list):
        head.append(_atom(e[i]))
        i += 1
    out = '\t' * ind + '(' + ' '.join(head)
    for x in e[i:]:
        out += '\n' + dump(x, ind + 1)
    return out + '\n' + '\t' * ind + ')'


_libcache = {}


def lib(name):
    if name not in _libcache:
        path = os.path.join(LIBDIR, name + '.kicad_sym')
        if name == '8bit_computer':   # project library, one level above scripts/
            path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name + '.kicad_sym')
        with open(path, encoding='utf-8') as f:
            _libcache[name] = parse(f.read())
    return _libcache[name]


def find(e, key):
    return [x for x in e if isinstance(x, list) and x and x[0] == key]


def get_symbol(lib_id):
    """Symbol definition from the library (with 'extends' flattened), named lib_id."""
    libname, symname = lib_id.split(':')
    syms = {s[1]: s for s in find(lib(libname), 'symbol')}
    s = syms[symname]
    ext = find(s, 'extends')
    if not ext:
        return [s[0], lib_id] + s[2:]
    basename = ext[0][1]
    base = syms[basename]
    props = {p[1]: p for p in find(s, 'property')}
    new = [Sym('symbol'), lib_id]
    for x in base[2:]:
        if isinstance(x, list) and x[0] == 'property' and x[1] in props:
            new.append(props.pop(x[1]))
        elif isinstance(x, list) and x[0] == 'symbol':
            new.append([x[0], symname + x[1][len(basename):]] + x[2:])
        else:
            new.append(x)
    new.extend(props.values())
    return new


def pins(lib_id):
    """pin number -> list of (unit, x, y, angle, name, etype, hidden)."""
    out = {}
    for sub in find(get_symbol(lib_id), 'symbol'):
        unit = int(re.search(r'_(\d+)_(\d+)$', sub[1]).group(1))
        for p in find(sub, 'pin'):
            at = find(p, 'at')[0]
            name = find(p, 'name')[0][1]
            num = find(p, 'number')[0][1]
            hidden = 'hide' in [str(x) for x in p if not isinstance(x, list)] or \
                any(x[0] == 'hide' and (len(x) < 2 or x[1] == 'yes') for x in p if isinstance(x, list))
            out.setdefault(num, []).append(
                (unit, float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                 name, str(p[1]), hidden))
    return out
