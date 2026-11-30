"""Build the publishable copies: docs/index.html (GitHub Pages) and sim/8bit_computer.net.

  python sim/trace.py          # refresh the signal trace first, if the board changed
  python scripts/make_site.py

- docs/index.html: the live-trace visualiser with the recorded trace embedded.
- sim/8bit_computer.net: the board netlist with the local source path stripped, so a fresh
  clone can run the simulator without KiCad installed.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HEAD = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '<meta name="description" content="Animated replay of the 8-bit breadboard computer PCB running '
        'programs, driven by a signal trace simulated from the board netlist.">\n')


def main():
    tpl = open(os.path.join(ROOT, 'sim', 'visualiser_template.html'), encoding='utf-8').read()
    trace = open(os.path.join(ROOT, 'sim', 'trace.json'), encoding='utf-8').read()
    page = tpl.replace('/*__TRACE__*/[]', trace)
    assert page != tpl, 'trace placeholder not found'
    # template starts with <title>/<meta>/<link>/<style>; everything up to </style> goes in <head>
    i = page.index('</style>') + len('</style>')
    html = HEAD + page[:i] + '\n</head>\n<body>\n' + page[i:] + '\n</body>\n</html>\n'
    os.makedirs(os.path.join(ROOT, 'docs'), exist_ok=True)
    with open(os.path.join(ROOT, 'docs', 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(html)
    open(os.path.join(ROOT, 'docs', '.nojekyll'), 'w').close()

    src = os.path.join(ROOT, 'output', '8bit_computer.net')
    if os.path.exists(src):
        net = open(src, encoding='utf-8').read()
        net = re.sub(r'\(source "[^"]*"\)', '(source "8bit_computer.kicad_sch")', net)
        with open(os.path.join(ROOT, 'sim', '8bit_computer.net'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(net)
    print('docs/index.html', len(html) // 1024, 'KB; sim/8bit_computer.net refreshed')


if __name__ == '__main__':
    main()
