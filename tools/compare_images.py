#!/usr/bin/env python3
"""Compare functions between two firmware builds (.elf), for the static safety gate.

For each function name it prints one of:
  identical     the same bytes, literal pool included
  address-only  different bytes, but the same instructions once every branch
                target and literal-pool address is replaced by symbol+offset
                in its own image, or by the bytes it points at for unnamed
                constant data (the code moved; it does the same thing)
  DIFFERS       a real change; the normalised diff follows
  missing       not in one of the images (inlined, renamed or removed)
  not-compared  a label without a size (assembly), so no extent to compare

Then it lists every call or branch to deep_sleep / sleep_stop, and every
WFI/WFE, in both images, and checks in the new image that deep_sleep has exactly
one caller, that the only WFI/WFE are in sleep_stop and ChibiOS's idle thread,
and that the image, padded to whole flash pages, is at most 65,536 bytes.

  python3 tools/compare_images.py OLD.elf NEW.elf [function ...]

With no function names it checks the DFU-critical list below (docs/SAFETY.md).
Needs arm-none-eabi-nm, -objdump and -objcopy. Reads the files only.

Exit status: 0 if every function is identical or address-only and the three
checks hold; 1 if anything is left for a person to read (a DIFFERS, a missing
or not-compared function, a failed check). A 1 is not a verdict: an intended
DIFFERS is fine once it has been read line by line and explained.
"""
import bisect
import difflib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DFU_CRITICAL = [
    "bootloader_jump", "rescue", "bootmagic_should_reset", "bootmagic_scan", "bootmagic",
    "hang_check", "HardFault_Handler", "blackbox_note", "blackbox_init", "matrix_scan_kb",
    "process_record_kb", "process_record_quantum", "process_record_quantum_helper",
    "reset_keyboard", "mcu_reset", "enter_bootloader_mode_if_requested", "shutdown_kb",
    "keyboard_pre_init_kb", "keyboard_post_init_kb", "deep_sleep", "sleep_stop",
    "housekeeping_task_kb",
    # On the way of both shortcuts: called right before bootloader_jump.
    "shutdown_quantum", "radio_release_now",
]
WATCH_CALLS = ["deep_sleep", "sleep_stop"]
WFI_ALLOWED = {"sleep_stop", "__idle_thread"}
MAX_IMAGE = 65536  # what flow2.py accepts and `restore` writes back
PAGE = 256


def run(*args: str) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, check=True).stdout
    except FileNotFoundError:
        sys.exit(f"STOP: {args[0]} is not installed (the Arm GNU toolchain, docs/BUILDING.md)")
    except subprocess.CalledProcessError as e:
        sys.exit(f"STOP: {' '.join(args)} failed:\n{e.stderr.strip()}")


class Image:
    def __init__(self, elf: str):
        self.elf = elf
        self.syms = []   # (address, size, name), sorted; Thumb bit cleared for code
        self.funcs = {}  # name -> [(address, size)] (static functions can share a name)
        for line in run("arm-none-eabi-nm", "-S", "-n", elf).splitlines():
            p = line.split()
            if len(p) == 4:
                addr, size, kind, name = int(p[0], 16), int(p[1], 16), p[2], p[3]
                if kind in "tTwW":
                    addr &= ~1
                    self.funcs.setdefault(name, []).append((addr, size))
                self.syms.append((addr, size, name))
            elif len(p) == 3:
                self.syms.append((int(p[0], 16) & ~1, 0, p[2]))
        self.syms.sort()
        self.starts = [s[0] for s in self.syms]
        self.labels = {s[2] for s in self.syms} - set(self.funcs)  # no size: not comparable
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "image.bin"
            run("arm-none-eabi-objcopy", "-O", "binary", elf, str(out))
            self.flash = out.read_bytes()

    def name(self, v: int) -> str:
        """symbol+offset for an address in flash or RAM, else the number itself."""
        if not (0x08000000 <= v < 0x08040000 or 0x20000000 <= v < 0x20010000):
            return hex(v)
        i = bisect.bisect_right(self.starts, v) - 1  # a Thumb pointer f|1 reads as f+1
        while i >= 0:
            a, size, n = self.syms[i]
            if v - a < max(size, 1) or (not size and v - a == 1):  # label, or label|1 (Thumb)
                return f"{n}+{v - a}"
            if size:  # only skip back over zero-sized labels
                break
            i -= 1
        # Unnamed constant data (strings, tables): name it by what is there, so that
        # data that only moved compares equal.
        off = v - 0x08000000
        if 0 <= off < len(self.flash):
            return f"data[{self.flash[off:off + 16].hex()}]"
        return f"?{v:#x}"

    def disassemble(self, addr: int, size: int) -> tuple[bytes, list[str]]:
        out = run("arm-none-eabi-objdump", "-d", f"--start-address={addr:#x}",
                  f"--stop-address={addr + size:#x}", self.elf)
        raw, text = bytearray(), []
        for line in out.splitlines():
            m = re.match(r"^\s+([0-9a-f]+):\t([0-9a-f ]+)\t(.*)$", line)
            if not m:
                continue
            for word in m.group(2).split():
                raw += bytes.fromhex(word)[::-1]  # objdump shows little-endian words reversed
            ins = re.sub(r"\s*[@;].*$", "", m.group(3)).strip()
            if ins.startswith(".word"):
                ins = ".word " + self.name(int(ins.split()[1], 16))
            else:
                ins = re.sub(r"\b([0-9a-f]{7,8}) <[^>]*>", lambda mm: self.name(int(mm.group(1), 16)), ins)
                ins = re.sub(r"\[pc, #\d+\]", "[pc]", ins)  # the pool's offset moves with the code
            text.append(ins)
        return bytes(raw), text

    def callers(self, targets: list[str]) -> list[tuple[str, str, str]]:
        """(calling function, target or "wfi", the line) for every call, branch and WFI/WFE."""
        found = []
        fn = None
        for line in run("arm-none-eabi-objdump", "-d", self.elf).splitlines():
            m = re.match(r"^[0-9a-f]+ <(.*)>:$", line)
            if m:
                fn = m.group(1)
                continue
            m = re.search(r"\t(bl|blx|b|b\.w|b\.n|b[a-z]{2}(?:\.[nw])?)\s+[0-9a-f]+ <([^>+]+)(\+0x[0-9a-f]+)?>", line)
            if m and m.group(2) in targets and m.group(2) != fn:
                found.append((fn, m.group(2), f"  {fn:32s} {line.strip()}"))
            if re.search(r"\t(wfi|wfe)\b", line):
                found.append((fn, "wfi", f"  {fn:32s} {line.strip()}   <- WFI/WFE"))
        return found


def compare(a: Image, b: Image, name: str) -> tuple[str, list[str]]:
    fa, fb = a.funcs.get(name, []), b.funcs.get(name, [])
    if name in a.labels or name in b.labels:
        return "not-compared (no size in the symbol table: a label or assembly)", []
    if not fa or not fb:
        return f"missing (old: {'yes' if fa else 'no'}, new: {'yes' if fb else 'no'})", []
    if len(fa) != len(fb):
        return f"DIFFERS ({len(fa)} vs {len(fb)} functions of this name)", []
    results, diff = [], []
    for (aa, sa), (ab, sb) in zip(fa, fb):
        ra, ta = a.disassemble(aa, sa)
        rb, tb = b.disassemble(ab, sb)
        if ra == rb:
            results.append("identical")
        elif ta == tb:
            results.append("address-only")
        else:
            results.append("DIFFERS")
            diff += [l for l in difflib.unified_diff(ta, tb, lineterm="", n=1) if not l.startswith(("---", "+++"))]
    worst = "DIFFERS" if "DIFFERS" in results else "address-only" if "address-only" in results else "identical"
    if len(fa) > 1:
        worst += f" ({len(fa)} functions of this name)"
    return worst, diff


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    for f in sys.argv[1:3]:
        if not Path(f).is_file():
            sys.exit(f"STOP: no such file: {f}")
    a, b = Image(sys.argv[1]), Image(sys.argv[2])
    names = sys.argv[3:] or DFU_CRITICAL
    print(f"old  {a.elf}\nnew  {b.elf}\n")
    counts = {}
    for n in names:
        verdict, diff = compare(a, b, n)
        counts[verdict.split()[0]] = counts.get(verdict.split()[0], 0) + 1
        print(f"{n:38s} {verdict}")
        for line in diff[:60]:
            print("    " + line)
        if len(diff) > 60:
            print(f"    ... {len(diff) - 60} more lines")
    print("\nsummary  " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    calls = {}
    for label, img in (("old", a), ("new", b)):
        calls[label] = img.callers(WATCH_CALLS)
        print(f"\ncalls to {' / '.join(WATCH_CALLS)} and WFI/WFE in the {label} image:")
        print("\n".join(c[2] for c in calls[label]) or "  none")

    sleepers = sorted({fn for fn, target, _ in calls["new"] if target == "deep_sleep"})
    wfi_in = sorted({fn for fn, target, _ in calls["new"] if target == "wfi"})
    size = -(-len(b.flash) // PAGE) * PAGE
    checks = [
        (len(sleepers) == 1, f"deep_sleep has one caller: {', '.join(sleepers) or 'none'}"),
        (set(wfi_in) <= WFI_ALLOWED, f"WFI/WFE only in {' and '.join(sorted(WFI_ALLOWED))}: found in {', '.join(wfi_in) or 'none'}"),
        (size <= MAX_IMAGE, f"image is {size} bytes in whole pages, at most {MAX_IMAGE}"),
    ]
    print("\nchecks on the new image:")
    for ok, text in checks:
        print(f"  {'ok    ' if ok else 'FAILED'}  {text}")
    to_read = sum(v for k, v in counts.items() if k not in ("identical", "address-only"))
    failed = sum(1 for ok, _ in checks if not ok)
    if to_read or failed:
        print(f"\nTO REVIEW: {to_read} function(s) not identical or address-only, {failed} check(s) failed.")
        sys.exit(1)
    print("\nNothing to review: every function identical or address-only, all checks ok.")


if __name__ == "__main__":
    main()
