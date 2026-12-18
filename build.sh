#!/bin/sh
# Build the Vial firmware for a Lofree Flow 2. Writes no hardware.
#
#   ./build.sh [variant] [vial|default]     (default: mac_100 vial)
#   ./build.sh all                          every variant, keymap vial
#
# Variants are the folders of vial/keyboards/lofree/flow2 that hold a
# keyboard.json: mac_100, mac_84, win_100, win_84, win_68 (docs/VARIANTS.md).
#
# Output: firmware/builds/flow2_<variant>_touch<TOUCH_MODE>_<keymap>.bin (and .elf).
#
# Environment:
#   TOUCH_MODE  1, 2 or 3 (default 3, the hardware-tested mode). See docs/TOUCHBAR.md.
#   VIAL_QMK    path to a vial-qmk checkout at $COMMIT (default: ./vial-qmk,
#               made by ./setup.sh). The build copies vial/keyboards/lofree into
#               it and rewrites its util/build_id.py; nothing else there changes
#               apart from its own .build/ directory.
#   BUILD_ID    6 hex digits, to use instead of the derived one. Only for checking
#               that a change to the source leaves an image byte for byte the same
#               (docs/BUILDING.md); never for an image that goes on a keyboard.
set -eu
cd "$(dirname "$0")"
SELF=$PWD/$(basename "$0") # for "all": $0 may be relative to where we were called from
# shasum is Perl's; some Linux systems only have coreutils' sha256sum (same output).
if command -v shasum >/dev/null; then sha256() { shasum -a 256 "$@"; }; else sha256() { sha256sum "$@"; }; fi
COMMIT=dd43959ae5c08d8a28d38a1acf7b04e86b14a344
SRC=vial/keyboards/lofree/flow2
VARIANT=${1:-mac_100}
KEYMAP=${2:-vial}
TOUCH_MODE=${TOUCH_MODE:-3}
export TOUCH_MODE # read by $SRC/rules.mk
QMK=${VIAL_QMK:-vial-qmk}

if [ "$VARIANT" = all ]; then
    for k in "$SRC"/*/keyboard.json; do
        sh "$SELF" "$(basename "$(dirname "$k")")" "$KEYMAP"
    done
    exit 0
fi
[ -f "$SRC/$VARIANT/keyboard.json" ] || { echo "No variant '$VARIANT'. Have: $(cd "$SRC" && ls -d */ | tr -d / | tr '\n' ' ')" >&2; exit 1; }
[ -d "$SRC/$VARIANT/keymaps/$KEYMAP" ] || { echo "Variant $VARIANT has no keymap '$KEYMAP'." >&2; exit 1; }
OUT=firmware/builds/flow2_${VARIANT}_touch${TOUCH_MODE}_$KEYMAP.bin

[ -d "$QMK" ] || { echo "No vial-qmk checkout at $QMK. Run ./setup.sh first (docs/BUILDING.md)." >&2; exit 1; }
[ "$(git -C "$QMK" rev-parse HEAD)" = "$COMMIT" ] || { echo "vial-qmk at $QMK must be at $COMMIT" >&2; exit 1; }
[ -f "$QMK/.venv/bin/activate" ] || { echo "$QMK/.venv is missing. Run ./setup.sh (docs/BUILDING.md)." >&2; exit 1; }

rm -rf "$QMK/keyboards/lofree"
cp -R vial/keyboards/lofree "$QMK/keyboards/lofree"
. "$QMK/.venv/bin/activate"

# Vial resets the saved keymap when BUILD_ID changes, and upstream picks it at
# random. Derive it from the source instead, so that the same source gives the
# same bytes. It covers the files this variant is built from: the shared ones
# (the top of $SRC) and the variant's own folder, with their relative paths. A
# change to another variant leaves this one's ID, and so its image, alone.
derive_id() {
    {
        echo "$COMMIT"
        { find "$SRC" -maxdepth 1 -type f ! -name '.*'; find "$SRC/$VARIANT" -type f ! -name '.*'; } | LC_ALL=C sort | while IFS= read -r f; do sha256 "$f"; done
    } | sha256 | cut -c1-6
}
ID=${BUILD_ID:-}
[ -n "$ID" ] || ID=$(derive_id)
echo "print('#define BUILD_ID ((uint32_t)0x$ID)')" > "$QMK/util/build_id.py"
[ -z "${BUILD_ID:-}" ] || echo "NOTE: BUILD_ID forced to 0x$ID. A check build, not one to flash."

TARGET=lofree_flow2_${VARIANT}_$KEYMAP
rm -rf "$QMK/.build/obj_$TARGET"
(cd "$QMK" && SOURCE_DATE_EPOCH=0 make SKIP_GIT=yes SKIP_VERSION=yes -j8 "lofree/flow2/$VARIANT:$KEYMAP")
mkdir -p firmware/builds
cp "$QMK/.build/$TARGET.elf" "${OUT%.bin}.elf" # symbols, for tools/compare_images.py
python3 - "$QMK/.build/$TARGET.bin" "$OUT" <<'PY'
import hashlib, pathlib, sys
b = pathlib.Path(sys.argv[1]).read_bytes()
b += b'\xff' * (-len(b) % 256)          # whole flash pages, as flow2.py requires
pathlib.Path(sys.argv[2]).write_bytes(b)
print(f"{sys.argv[2]}  {len(b)} bytes, {65536 - len(b)} bytes left below 64 KiB\nsha256 {hashlib.sha256(b).hexdigest()}")
PY
