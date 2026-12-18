#!/usr/bin/env python3
"""Make .hex files for QMK Toolbox from the builds in firmware/builds/. Writes no hardware.

  python3 tools/make_hex.py VERSION        e.g. v0.2.0

One file per variant, in firmware/hex/, in the same form as Lofree's own update
files: they start at 0x08000000 and end with the reset address. The bytes are those
of the .bin. Each file is read back and compared before its hash is written down.
A predicted board (flow2.PREDICTED) also gets its .bin, for flow2.py, which checks the
keyboard; QMK Toolbox does not.
"""
import hashlib
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE / "tools")]
import flow2
from gen_variant import load

LAYOUT = {"mac": "MAC", "win": "WINDOWS"}


def record(addr: int, kind: int, data: bytes) -> str:
    b = bytes([len(data), addr >> 8, addr & 0xFF, kind]) + data
    return ":" + (b + bytes([-sum(b) & 0xFF])).hex().upper() + "\r\n"


def to_hex(image: bytes) -> str:
    assert len(image) <= 0x10000
    return (record(0, 4, struct.pack(">H", flow2.FLASH >> 16))
            + "".join(record(a, 0, image[a:a + 16]) for a in range(0, len(image), 16))
            + record(0, 5, struct.pack(">I", struct.unpack_from("<I", image, 4)[0]))
            + record(0, 1, b""))


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = HERE / "firmware" / "hex"
    out.mkdir(parents=True, exist_ok=True)
    sums = []
    for variant in flow2.BOARDS:
        image = (HERE / f"firmware/builds/flow2_{variant}_touch3_vial.bin").read_bytes()
        if flow2.board(image) != variant or flow2.vector_problems(image):
            sys.exit(f"the build for {variant} is not a {variant} image")
        tested = bool(flow2.identify(image))
        layout, keys = variant.split("_")
        path = out / f"flow2-vial-{sys.argv[1]}-{LAYOUT[layout]}-{keys}-key-{'TESTED' if tested else 'EXPERIMENTAL'}.hex"
        path.write_bytes(to_hex(image).encode())
        if load(path) != image:
            sys.exit(f"{path} does not read back as the image")
        sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        if variant in flow2.PREDICTED:
            path = out / f"flow2_{variant}_touch3_vial.bin"
            path.write_bytes(image)
            sums.append(f"{hashlib.sha256(image).hexdigest()}  {path.name}\n")
        print(f"{path.relative_to(HERE)}\n  image {len(image)} bytes, sha256 {hashlib.sha256(image).hexdigest()}")
    (out / "SHA256SUMS").write_text("".join(sums))


if __name__ == "__main__":
    main()
