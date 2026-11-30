"""EEPROM images for the board (Ben Eater's layout, with CF/ZF conditional jumps).

Microcode ROM address:  A0-A2 step | A3-A6 opcode | A7 byte select | A8 CF | A9 ZF
  A7=0 -> high byte (U47: HLT MI RI RO IO II AI AO), A7=1 -> low byte (U52: EO SU BI OI CE CO J FI)
Display ROM address:    A0-A7 value | A8-A9 digit (0 ones .. 3 sign) | A10 signed mode
  data bits: D0=G D1=F D2=E D3=D D4=C D5=B D6=A D7=DP
"""
HLT, MI, RI, RO, IO, II, AI, AO = (1 << b for b in range(15, 7, -1))
EO, SU, BI, OI, CE, CO, J, FI = (1 << b for b in range(7, -1, -1))

FETCH = [MI | CO, RO | II | CE]
OPS = {
    0x0: ('NOP', []),
    0x1: ('LDA', [IO | MI, RO | AI]),
    0x2: ('ADD', [IO | MI, RO | BI, EO | AI | FI]),
    0x3: ('SUB', [IO | MI, RO | BI, EO | AI | SU | FI]),
    0x4: ('STA', [IO | MI, AO | RI]),
    0x5: ('LDI', [IO | AI]),
    0x6: ('JMP', [IO | J]),
    0x7: ('JC', []),
    0x8: ('JZ', []),
    0xE: ('OUT', [AO | OI]),
    0xF: ('HLT', [HLT]),
}
MNEMONIC = {name: op for op, (name, _) in OPS.items()}


def microcode():
    rom = bytearray(2048)
    for flags in range(4):          # bit0 = CF (A8), bit1 = ZF (A9)
        cf, zf = flags & 1, flags >> 1 & 1
        for op in range(16):
            name, steps = OPS.get(op, ('NOP', []))
            if name == 'JC' and cf or name == 'JZ' and zf:
                steps = [IO | J]
            word = (FETCH + steps + [0] * 8)[:8]
            for step in range(8):
                for sel in range(2):
                    addr = flags << 8 | sel << 7 | op << 3 | step
                    rom[addr] = (word[step] & 0xFF) if sel else (word[step] >> 8)
    return bytes(rom)


DIGITS = [0x7E, 0x30, 0x6D, 0x79, 0x33, 0x5B, 0x5F, 0x70, 0x7F, 0x7B]
MINUS = 0x01


def display():
    rom = bytearray(2048)
    for v in range(256):
        rom[v] = DIGITS[v % 10]
        rom[256 + v] = DIGITS[v // 10 % 10] if v >= 10 else 0
        rom[512 + v] = DIGITS[v // 100] if v >= 100 else 0
        rom[768 + v] = 0
        s = v - 256 if v > 127 else v
        a = abs(s)
        base = 1024
        rom[base + v] = DIGITS[a % 10]
        rom[base + 256 + v] = DIGITS[a // 10 % 10] if a >= 10 else 0
        rom[base + 512 + v] = DIGITS[a // 100] if a >= 100 else 0
        rom[base + 768 + v] = MINUS if s < 0 else 0
    return bytes(rom)


SEG_TO_CHAR = {d: str(i) for i, d in enumerate(DIGITS)}
SEG_TO_CHAR.update({0: ' ', MINUS: '-'})


def assemble(lines):
    """lines: list of (addr, 'MNEM arg') or (addr, int)."""
    mem = [0] * 16
    for addr, ins in lines:
        if isinstance(ins, int):
            mem[addr] = ins
        else:
            parts = ins.split()
            mem[addr] = MNEMONIC[parts[0]] << 4 | (int(parts[1]) if len(parts) > 1 else 0)
    return mem
