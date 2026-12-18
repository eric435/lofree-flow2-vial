"""Boot the Vial build from reset in the emulator and test it. Touches no hardware.

  .venv/bin/python tools/emulate_vial.py [IMAGE] [ELF] [STOCK_DUMP]

Defaults: the TOUCH_MODE=3 mac_100 build in firmware/builds/ and your stock dump
firmware/stock/flow2_full.bin (made by `flow2.py backup`). Any variant works: give its
image, .elf and stock, which can be Lofree's .hex. The pins and the keymap the keys are
checked against are read from the stock file, not from our build. Takes about 15 s.

Checks: it boots to the main loop; every key on stock's matrix position sends the
keycode in stock's own keymap; settings stay off the SPI flash block stock uses;
and each route back to DFU ends in the ROM bootloader. The slider is on wired and
the radio module is missing (it never answers). Wireless, deep sleep and the touch
bar are not tested here (docs/SAFETY.md).

Not covered: real USB, the SPI flash chip itself (its driver calls are replaced
by a RAM copy), electrical timing, and interrupt timing (time is moved by hand,
and the radio UART's interrupt handler is called between loops).
"""
import re, struct, subprocess, sys
from unicorn import *
from unicorn.arm_const import *

IMG = sys.argv[1] if len(sys.argv) > 1 else 'firmware/builds/flow2_mac_100_touch3_vial.bin'
ELF = sys.argv[2] if len(sys.argv) > 2 else IMG[:-4] + '.elf'
STOCK = sys.argv[3] if len(sys.argv) > 3 else 'firmware/stock/flow2_full.bin'
import hashlib, os
for f, what in ((IMG, 'image'), (ELF, '.elf'), (STOCK, 'stock dump (third argument; made by `flow2.py backup`)')):
    if not os.path.isfile(f): sys.exit(f"STOP: no {what} at {f}")
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import flow2, gen_variant
fw = open(IMG, 'rb').read()
stock = gen_variant.load(STOCK)[:65536]
# Both files must be the same known board: otherwise every key check would fail for no good reason.
VARIANT = flow2.board(fw)
if not (flow2.identify(stock) or '').startswith('STOCK'):
    sys.exit(f"STOP: {STOCK} is not a stock firmware this project knows (flow2.py identify).")
if not VARIANT or flow2.board(stock) != VARIANT:
    sys.exit(f"STOP: {IMG} is for {VARIANT}, but {STOCK} is from {flow2.board(stock)}.")
T = gen_variant.tables(stock)
sym = {}
for l in subprocess.check_output(['arm-none-eabi-nm', ELF], text=True).splitlines():
    p = l.split()
    if len(p) == 3: sym[p[2]] = int(p[0], 16) & ~(1 if p[1] in 'tTW' else 0)
pin = lambda p: ('ABCD'.index(p[0]), int(p[1:]))
COLS, ROWS = [pin(p) for p in T['cols']], [pin(p) for p in T['rows']]   # from stock, not from our build
KM = lambda l, r, c: T['keymap'][l][r][c]
def key(code, layer=0):
    """The matrix position of a stock keycode."""
    return next((r, c) for r in range(len(ROWS)) for c in range(len(COLS)) if KM(layer, r, c) == code)
ROM = 0x1FFFE000
UART3, TRAMP = 0x40008400, 0x08038000
SLIDER = dict(wired=(1, 0), wireless=(1, 1), off=(0, 1), between=(0, 0))                # PB9, PC14
UID = bytes(range(0x10, 0x1C))                                                          # fake chip ID
REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
fails = 0
def check(name, ok, note=''):
    global fails; fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {name}  {note}")

class Board:
    def __init__(s, slider='wired', radio=None):
        s.slider, s.radio, s.power, s.charging, s.now = slider, radio, 1, 0, 0
        s.uart = {}; s.uart_log = []; s.rx = bytearray(); s.tx = bytearray(); s.back = None; s.irqs = 0
        u = s.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.mem_map(0x08000000, 0x40000); u.mem_write(0x08000000, fw)
        u.mem_map(0x20000000, 0x7000); u.mem_write(0x20000000, b'\xa5' * 0x7000)   # 28 KiB, not zeroed
        u.mem_map(0x40000000, 0x20000); u.mem_map(0xE0000000, 0x100000)
        u.mem_map(0x1FFFE000, 0x2000); u.mem_write(ROM, struct.pack('<II', 0x20001000, ROM + 0x101))
        u.mem_write(0x1FFFF204, UID); u.mem_write(TRAMP, b'\x00\xbf' * 2)
        u.hook_add(UC_HOOK_MEM_WRITE, s.uart_wr, begin=UART3, end=UART3 + 0xFF)
        u.hook_add(UC_HOOK_CODE, s.irq_done, begin=TRAMP, end=TRAMP)
        s.mode = [[0] * 16 for _ in range(4)]; s.pull = [[0] * 16 for _ in range(4)]
        s.odr = [0] * 4; s.mask = [0] * 4; s.keys = set(); s.reports = []; s.spi = bytearray(b'\xff' * 0x80000)
        s.erased = []; s.written = []; s.loops = 0; s.want = None; s.reset = s.rom = False; s.slept = []
        u.hook_add(UC_HOOK_MEM_WRITE, s.wr, begin=0x40000000, end=0x40000FFF)
        u.hook_add(UC_HOOK_MEM_READ, s.rd, begin=0x40000000, end=0x4001FFFF)
        u.hook_add(UC_HOOK_MEM_WRITE, s.scb, begin=0xE000ED0C, end=0xE000ED0F)
        s.cyc = 0; u.hook_add(UC_HOOK_MEM_READ, s.cyccnt, begin=0xE0001004, end=0xE0001007)
        u.hook_add(UC_HOOK_CODE, s.in_rom, begin=ROM, end=ROM + 0x1FFF)
        for n, f in dict(chThdSleep=s.sleep, flash_init=s.ret, flash_read_range=s.fread, flash_write_range=s.fwrite,
                         flash_erase_block=s.ferase, send_keyboard=s.kb, send_nkro=s.other, send_extra=s.other,
                         send_mouse=s.other, keyboard_task=s.loop, chSchGoSleepS=s.stuck).items():
            u.hook_add(UC_HOOK_CODE, f, begin=sym[n], end=sym[n])
    # GPIO
    def wr(s, u, a, addr, sz, v, _):
        p, o = (addr - 0x40000000) >> 10, addr & 0x3FF
        if o == 0x30: s.mask[p] = v
        elif o in (0, 0xC):
            for i in range(16):
                if not s.mask[p] >> i & 1: (s.mode if o == 0 else s.pull)[p][i] = v >> 2 * i & 3
        elif o == 0x14: s.odr[p] = v & 0xFFFF
        elif o == 0x18: s.odr[p] = (s.odr[p] & ~(v >> 16)) | v & 0xFFFF
        elif o == 0x28: s.odr[p] &= ~v
    low = lambda s, pin: s.mode[pin[0]][pin[1]] == 1 and not s.odr[pin[0]] >> pin[1] & 1
    def rd(s, u, a, addr, sz, v, _):
        if addr == 0x40010458: u.mem_write(addr, b'\1\0\0\0')                      # crystal ready
        elif addr == 0x4001047C: u.mem_write(addr, b'\3\0\0\0')                    # PLL ready
        elif addr < 0x40001000 and addr & 0x3FF == 0x10:
            p, x = (addr - 0x40000000) >> 10, 0
            for i in range(16):
                hi = s.odr[p] >> i & 1 if s.mode[p][i] == 1 else s.pull[p][i] == 1
                if (p, i) == (1, 9): hi = SLIDER[s.slider][0]
                if (p, i) == (2, 14): hi = SLIDER[s.slider][1]
                if (p, i) == (2, 15): hi = s.power
                if (p, i) == (3, 2) and s.charging: hi = 0
                if (p, i) in ROWS and any(ROWS[r] == (p, i) and s.low(COLS[c]) for r, c in s.keys): hi = 0
                x |= bool(hi) << i
            u.mem_write(addr, struct.pack('<I', x))
        elif addr == UART3 + 0x14: u.mem_write(addr, struct.pack('<I', 0x60 | bool(s.rx)))   # sent, and data ready?
        elif addr == UART3: u.mem_write(addr, struct.pack('<I', s.rx.pop(0) if s.rx else 0))
    # radio UART: registers, and its interrupt handler called between loops
    def uart_wr(s, u, a, addr, sz, v, _):
        r = addr - UART3; s.uart_log.append((r, v))
        if r == 0 and not s.uart.get(0xC, 0) & 0x80: s.tx.append(v & 0xFF); return
        s.uart[r] = v
    def irq(s, u):
        """Enter the UART3 handler if it has work; returns True if it did."""
        ier = s.uart.get(4, 0)
        if not (ier & 2 or ier & 1 and s.rx): return False
        if s.back is None: s.back = u.reg_read(UC_ARM_REG_LR), u.reg_read(UC_ARM_REG_PC), [u.reg_read(r) for r in REGS]
        s.irqs += 1
        u.reg_write(UC_ARM_REG_LR, TRAMP | 1); u.reg_write(UC_ARM_REG_PC, sym['VectorC0'] | 1); return True
    def irq_done(s, u, *_):
        if s.radio and s.tx: s.radio.heard(s, bytes(s.tx)); s.tx.clear()
        if s.irq(u): return
        lr, pc, regs = s.back; s.back = None; s.served = True
        for r, v in zip(REGS, regs): u.reg_write(r, v)
        u.reg_write(UC_ARM_REG_LR, lr); u.reg_write(UC_ARM_REG_PC, pc | 1)
    def serve(s, u):
        """At the top of a hooked call. True = the call will be entered again after the interrupt."""
        if s.served: s.served = False; return False
        if s.radio: s.radio.tick(s)
        return s.irq(u)
    served = False
    def cyccnt(s, u, a, addr, *_): s.cyc += 200; u.mem_write(0xE0001004, struct.pack('<I', s.cyc & 0xFFFFFFFF))
    # firmware calls
    def ret(s, u, *_, v=0): u.reg_write(UC_ARM_REG_R0, v); u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    def args(s): return [s.u.reg_read(r) for r in REGS]
    def time(s, ticks):
        s.now += ticks / 100
        t, = struct.unpack('<I', s.u.mem_read(CH + 28, 4)); s.u.mem_write(CH + 28, struct.pack('<I', (t + ticks) & 0xFFFFFFFF))
    def sleep(s, u, *_):
        if s.serve(u): return
        s.time(s.args()[0]); s.ret(u)
    def stuck(s, u, *_): s.slept.append(hex(u.reg_read(UC_ARM_REG_LR))); u.emu_stop()
    def fread(s, u, *_): a, p, n, _ = s.args(); u.mem_write(p, bytes(s.spi[a:a + n])); s.ret(u)
    def fwrite(s, u, *_): a, p, n, _ = s.args(); s.written.append((a, n)); s.spi[a:a + n] = bytes(x & y for x, y in zip(s.spi[a:a + n], u.mem_read(p, n))); s.ret(u)
    def ferase(s, u, *_): a = s.args()[0]; s.erased.append(a); s.spi[a:a + 0x10000] = b'\xff' * 0x10000; s.ret(u)
    def kb(s, u, *_): s.reports.append(bytes(u.mem_read(s.args()[0], 8))); s.ret(u)
    def other(s, u, a, *_): s.reports.append(('other', a == sym['send_extra'], bytes(u.mem_read(s.args()[0], 5)))); s.ret(u)
    def loop(s, u, *_):
        if s.serve(u): return
        s.loops += 1; s.time(100)                                                   # 1 ms per loop (100 kHz tick)
        if s.want is not None and s.loops >= s.want: u.emu_stop()
    def scb(s, u, a, addr, sz, v, _):
        if v >> 16 == 0x05FA and v & 4: s.reset = True; u.emu_stop()
    def in_rom(s, u, *_): s.rom = True; u.emu_stop()
    # driving it
    def boot(s):
        s.reset = s.rom = False; sp, pc = struct.unpack_from('<II', fw)
        s.mode = [[0] * 16 for _ in range(4)]; s.pull = [[0] * 16 for _ in range(4)]; s.odr = [0] * 4; s.mask = [0] * 4
        s.u.reg_write(UC_ARM_REG_CONTROL, 0); s.u.reg_write(UC_ARM_REG_BASEPRI, 0); s.u.reg_write(UC_ARM_REG_MSP, sp); s.pc = pc
        s.loops = 0; s.run(5, 60_000_000)
    def run(s, loops, count=0):
        if s.reset or s.rom: return
        s.want = s.loops + loops
        s.u.emu_start(s.pc | 1, 0xFFFFFFFE, count=count or loops * 400_000)
        s.pc = s.u.reg_read(UC_ARM_REG_PC)
        assert not s.slept, f'main thread blocked, called from {s.slept}'
        assert s.reset or s.rom or s.loops >= s.want, f'no main loop, stopped at {s.pc:#x}'
    def after_reset(s):   # RAM survives a reset; does early boot hand over to the ROM?
        ok = s.reset; s.boot_quiet(); return ok and s.rom
    def boot_quiet(s):
        try: s.boot()
        except AssertionError: pass
    def tap(s, *ks):
        s.reports = []; s.keys |= set(ks); s.run(12); d = s.reports; s.reports = []; s.keys -= set(ks); s.run(12); return d, s.reports

# the ChibiOS instance: timer_read32 and hang_check both read [ch + 28]
CH = sym.get('ch0') or struct.unpack_from('<I', fw, 0x258)[0]
def main():
    print(IMG)
    print('\nBoot'); b = Board(); b.boot()
    check('reaches the main loop from reset', b.loops >= 5)
    check('settings: erases and writes only flash block 1 (stock uses block 0)',
          set(b.erased) <= {0x10000} and b.written and all(0x10000 <= a and a + n <= 0x12000 for a, n in b.written), f'erased {[hex(x) for x in b.erased]}, {len(b.written)} writes')
    check('no keys sent with nothing pressed', not any(any(r) for r in b.reports if isinstance(r, bytes)))
    check('lock lights and radio light off at start', b.low((2, 9)) and b.low((1, 8)) and b.low((1, 7)))
    n = len(b.erased); b.boot(); check('second start keeps the settings (no erase)', len(b.erased) == n)
    b.raw = []
    def raw(u, *_): b.raw.append(bytes(u.mem_read(b.args()[0], 32))); b.ret(u)
    b.u.hook_add(UC_HOOK_CODE, raw, begin=sym['raw_hid_send'], end=sym['raw_hid_send'])
    def hid(*cmd):
        b.u.mem_write(0x08030100, bytes(cmd) + bytes(32 - len(cmd))); b.u.mem_write(0x20006E00, bytes(cmd) + bytes(32 - len(cmd)))
        b.u.reg_write(UC_ARM_REG_R0, 0x20006E00); b.u.reg_write(UC_ARM_REG_R1, 32); b.u.reg_write(UC_ARM_REG_LR, 0x08030001)
        b.u.emu_start(sym['raw_hid_receive'] | 1, 0x08030000, count=2_000_000); return b.raw[-1]
    r = hid(0xFE, 0x00); cfg = Path(__file__).resolve().parent.parent / f'vial/keyboards/lofree/flow2/{VARIANT}/keymaps/vial/config.h'
    uid = bytes(int(x, 16) for x in re.search(r'VIAL_KEYBOARD_UID \{([^}]*)\}', cfg.read_text()).group(1).split(','))
    check('Vial: answers "who are you" with this keyboard\'s ID', r[4:12] == uid, r[:12].hex(' '))
    r = hid(0x04, 0, *key(0x14)); check('VIA: reads a key (layer 0, Q)', r[4:6] == b'\x00\x14', r[:6].hex(' '))
    r = hid(0x11); check('VIA: 6 layers', r[1] == 6, r[:2].hex(' '))
    b = Board(); b.boot()

    print('\nKeys (expected codes read from the stock firmware)')
    def keys(layer, name):
        good = skipped = 0; bad = []
        for r in range(len(ROWS)):
            for c in range(len(COLS)):
                want = KM(layer, r, c)
                if not want: continue
                down, up = b.tap((r, c))
                if want < 0xA5 or 0xE0 <= want < 0xE8:
                    exp = bytes([1 << want - 0xE0] + [0] * 7) if want >= 0xE0 else bytes([0, 0, want] + [0] * 5)
                    ok = down[-1:] == [exp] and len(down) == 1 and up == [bytes(8)]
                elif want < 0xC0: ok = len(down) == 1 and down[0][0] == 'other'       # media, brightness
                else: skipped += 1; continue                                          # Fn, custom, backlight
                good += ok; bad += [] if ok else [(r, c, hex(want), down, up)]
        check(f'{name}: {good} keys send the right code once and release', good and not bad, str(bad[:3]) if bad else '')
        print(f'        {skipped} keys not compared: Fn, backlight and stock\'s own keycodes')
    keys(0, 'base layer')
    if VARIANT.startswith('win_'):
        fn, n = key(0x5221), key(0x5202, 1)                                           # Fn, and N on its layer
        b.keys = {fn}; b.run(20); b.keys |= {n}; b.run(20); b.keys = set(); b.run(40)
        keys(2, 'Windows layer, after Fn + N')
        fn, m = key(0x5223, 2), key(0x5200, 3)
        b.keys = {fn}; b.run(20); b.keys |= {m}; b.run(20); b.keys = set(); b.run(40)
        keys(0, 'Mac layer again, after Fn + M')
    down, _ = b.tap(key(0x25), key(0x0C)); check('i and 8 pressed in one scan: no doubled key', all(x.count(0x0C) <= 1 for x in down) and len(down) == 2, str([x.hex() for x in down]))
    down, _ = b.tap(key(0x0C), key(0x12)); codes = [set(x[2:]) - {0} for x in down]
    check('i + o in one scan (doubled on stock): i, then i + o', codes == [{0x0C}, {0x0C, 0x12}], str(codes))

    print('\nWays back to DFU')
    ESC, SHIFT, FN = key(0x29), key(0xE1), key(0x5221)
    b = Board(); b.boot(); b.keys = {FN}; b.run(20); b.keys |= {SHIFT}; b.run(20); b.keys |= {ESC}; b.run(40)
    if not b.reset: b.keys = set(); b.run(700)
    check('Fn + Left Shift + Esc -> ROM bootloader', b.after_reset())
    b = Board(); b.boot(); b.keys = {ESC, SHIFT}; b.run(1900); early = b.reset; b.run(200)
    check('Esc + Left Shift: not at 1.9 s, yes by 2.1 s -> ROM bootloader', not early and b.after_reset())
    b = Board(); b.boot(); b.keys = {ESC}; b.run(2500); check('Esc alone for 2.5 s: nothing', not b.reset)
    b = Board(); b.boot(); b.u.mem_write(sym['USBD1'], b'\5'); b.keys = {ESC, SHIFT}
    try: b.run(3, 60_000_000)      # it stops at a loop start, so 1 would not move
    except AssertionError: pass
    check('Esc + Left Shift while the computer sleeps -> ROM bootloader', b.after_reset())
    def call(b, name):
        b.u.mem_write(0x08030000, b'\x00\xbf' * 4); b.u.reg_write(UC_ARM_REG_LR, 0x08030001)
        b.u.emu_start(sym[name] | 1, 0x08030000, count=100000)
    b = Board(); b.boot(); b.time(9_000 * 100); call(b, 'hang_check'); early = b.reset; b.time(1_500 * 100); call(b, 'hang_check')
    check('main loop stopped: not at 9 s, yes by 10.5 s -> ROM bootloader', not early and b.after_reset())
    for v, n in ((3, 'HardFault'), (4, 'MemManage'), (5, 'BusFault'), (6, 'UsageFault')):
        b = Board(); b.boot(); h, = struct.unpack_from('<I', fw, v * 4)
        b.u.emu_start(h | 1, 0xFFFFFFFE, count=100000); check(f'{n} vector -> ROM bootloader', b.after_reset())
    b = Board(); b.keys = {ESC}; b.boot_quiet(); check('Esc held while starting -> ROM bootloader', b.after_reset())
    b = Board(); b.boot(); check('normal start does not go to the bootloader', not b.rom and not b.reset)
    print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}"); sys.exit(bool(fails))


if __name__ == '__main__': main()
