# 8bit_cpu

A PCB version of the Ben Eater 8-bit breadboard computer. Simulator made by claude.

A single-board, through-hole PCB of the classic 8-bit breadboard computer (Ben Eater style: 74LS logic, 16 bytes of RAM, EEPROM microcode, 4-digit display). The design ships with a netlist-level simulator and an animated visualiser.

**Live visualiser:** the `docs/` folder is published with GitHub Pages. It replays the board running three programs, half a clock cycle at a time.

![Board, top view](fab/8bit_computer_3d_top.png)

## What's here

| Path | Contents |
|---|---|
| `8bit_computer.kicad_pro` / `.kicad_sch` / `.kicad_pcb` | KiCad 10 project: root sheet plus 10 module sheets, and a routed 2-layer PCB |
| `0x_*.kicad_sch` | Clock, A/B registers, instruction register, ALU & flags, MAR, RAM, program counter, output, control logic |
| `8bit_computer.kicad_sym`, `sym-lib-table` | Project symbols: 74LS189, 28C16, and a 74LS245 with bidirectional port pins |
| `fab/` | JLCPCB Gerber + drill zip, BOM, schematic PDF, DRC and ERC reports |
| `sim/` | Netlist simulator, ROM images (microcode and display decoder), test programs, fault-injection check |
| `docs/` | The visualiser web page (GitHub Pages) |
| `scripts/` | Generators that build the schematics, place, route-import and finish the PCB |

## Board

- Rev 2: 2 layers, 1.6 mm. Signals and VCC (0.5 mm tracks) are routed on both sides, and GND is poured on both sides.
- 267 × 334 mm, 286 parts, all through-hole (DIP sockets recommended), 4 × M3 mounting holes
- Rules: JLCPCB 2-layer standard (0.2 mm track/space, 0.6/0.3 mm vias)
- KiCad DRC: 0 errors, 0 warnings, 0 unconnected, schematic parity clean
- Rev 1 (4 layers, 358 × 457 mm, with inner GND/VCC planes) is the same circuit in a larger layout. To rebuild it, run `build_pcb.py` and `place_pcb.py` without `--layers=2` / `--compact`.
- ERC: 0 errors. The 4 warnings are the instruction register's unused 74LS245 inputs, which are tied to GND on purpose.
- 5 V input on a 5.5 × 2.1 mm barrel jack with a power switch and LED

**Parts to know about:** the 74LS189 RAM is obsolete, so look for new-old-stock 74LS189 or 74S189. The three 28C16 EEPROMs must be programmed before use. `sim/roms.py` generates the images:

- `microcode()` goes into **U47 and U52**. Both chips get the same image; A7 selects the byte.
- `display()` goes into **U45**, the 7-segment decoder.

## Instruction set

| Op | Mnemonic | | Op | Mnemonic |
|---|---|---|---|---|
| 0 | NOP | | 6 | JMP addr |
| 1 | LDA addr | | 7 | JC addr |
| 2 | ADD addr | | 8 | JZ addr |
| 3 | SUB addr | | E | OUT |
| 4 | STA addr | | F | HLT |
| 5 | LDI value | | | |

Control word, MSB first: `HLT MI RI RO IO II AI AO | EO SU BI OI CE CO J FI`

## Simulate the board

The simulator reads the board netlist and models every chip pin by pin. It enters programs through the board's own front panel (RUN/PROG, address and data DIP switches, WRITE) and reads the result off the 7-segment displays.

```
python sim/run_tests.py     # 3 test programs: 28+14=42, countdown with JZ, count past 255 with JC
python sim/fault_check.py   # injects 12 wiring faults and checks that the tests catch all of them
python sim/trace.py         # records the signal trace used by the visualiser
python scripts/make_site.py # rebuilds docs/index.html from the trace
```

It needs only Python 3, because `sim/8bit_computer.net` is committed. It checks logic and wiring, not timing or analog behaviour (555 frequencies, LED current, propagation delays).

**Testing the routed board itself.** `sim/pcb_netlist.py` reads every pad's net from `8bit_computer.kicad_pcb` and writes `sim/pcb_board.net`; the tests can then run against the board file instead of the schematic. It needs KiCad's Python:

```
"%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" sim/pcb_netlist.py
set SIM_NETLIST=sim/pcb_board.net
python sim/run_tests.py
```

On rev 2 the board's 1,250 pad connections match the schematic exactly, and all three programs pass on them.

## Rebuild the design

The schematics are generated, so edit `scripts/modules.py`, `modules2.py` and `build.py`, not the `.kicad_sch` files. Then run:

```
python scripts/build.py     # regenerate schematics (UUIDs are deterministic, so PCB links survive)
```

The PCB steps use KiCad's bundled Python:

1. `build_pcb.py --force --layers=2` creates the board from the netlist. Use a fresh board for every placement run.
2. `place_pcb.py --compact --colw=110` places the modules and adds the outline, holes and silkscreen.
3. Routing is done externally with [Freerouting](https://github.com/freerouting/freerouting) 2.5.0 through Specctra DSN/SES.
4. `import_route.py`, then `fix_widths.py`, then `finish_pcb.py` (adds the GND pours).
5. Run DRC, then `fix_thermals.py` / `fix_clearance.py` / `nudge_via.py` / `fix_silk.py` for anything it reports.

Both `build_pcb.py` and `place_pcb.py` refuse to overwrite routed work without `--force`.

## License

You're free to use, modify, build, sell and build on top of this project. It is licensed in two parts:

| What | License | File |
|---|---|---|
| **Hardware**: KiCad schematics, PCB, symbol library, Gerbers/drill, BOM (`*.kicad_*`, `sym-lib-table`, `fab/`) | [CERN-OHL-P v2](LICENSE-HARDWARE) (permissive open hardware) | `LICENSE-HARDWARE` |
| **Software**: simulator, generator scripts, visualiser (`sim/`, `scripts/`, `docs/`) | [MIT](LICENSE) | `LICENSE` |

Copyright (c) 2026 kocko1. If you build on it, keep the copyright notice and license files. The source for the hardware is this repository: https://github.com/kocko1/8bit_cpu

## Credits

The architecture follows Ben Eater's 8-bit breadboard computer series. This repository is an independent PCB layout and simulation of that design.
https://eater.net/8bit
