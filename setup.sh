#!/bin/sh
# One-time setup for ./build.sh: fetch vial-qmk at the commit this port is built
# and tested on, with the submodules the WB32 build needs, and a Python venv
# with QMK's tools. Writes only into the checkout (default ./vial-qmk).
#
#   ./setup.sh                 (or VIAL_QMK=/some/path ./setup.sh)
#
# Needs: git, make, python3 (3.9 or later; uv is used if installed), and the Arm
# GNU toolchain (arm-none-eabi-gcc). See docs/BUILDING.md.
set -eu
cd "$(dirname "$0")"
URL=https://github.com/vial-kb/vial-qmk
COMMIT=dd43959ae5c08d8a28d38a1acf7b04e86b14a344
QMK=${VIAL_QMK:-vial-qmk}

for t in git make python3 arm-none-eabi-gcc; do
    command -v "$t" >/dev/null || { echo "missing: $t (docs/BUILDING.md)" >&2; exit 1; }
done
command -v wb32-dfu-updater_cli >/dev/null || echo "note: wb32-dfu-updater_cli is not installed; you need it to flash, not to build (docs/FLASHING.md)"

if [ -d "$QMK/.git" ] && [ "$(git -C "$QMK" rev-parse HEAD)" = "$COMMIT" ]; then
    echo "$QMK is already at $COMMIT"
else
    [ ! -e "$QMK" ] || { echo "$QMK exists but is not vial-qmk at $COMMIT. Move it away or set VIAL_QMK." >&2; exit 1; }
    git init -q "$QMK"
    git -C "$QMK" remote add origin "$URL"
    git -C "$QMK" fetch --depth 1 origin "$COMMIT"
    git -C "$QMK" checkout -q --detach FETCH_HEAD
fi

SUBS="lib/chibios lib/chibios-contrib lib/printf lib/lufa"
# shellcheck disable=SC2086
git -C "$QMK" submodule update --init --depth 1 $SUBS || git -C "$QMK" submodule update --init $SUBS

if [ ! -x "$QMK/.venv/bin/python" ]; then
    if command -v uv >/dev/null; then
        uv venv --python 3.11 "$QMK/.venv"
        uv pip install --python "$QMK/.venv/bin/python" -r "$QMK/requirements.txt" qmk
    else
        python3 -m venv "$QMK/.venv"
        "$QMK/.venv/bin/pip" install -r "$QMK/requirements.txt" qmk
    fi
fi
echo "Ready. Build with: ./build.sh"
