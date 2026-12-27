#!/usr/bin/env bash
# The soldier's hard-plate outfit "field_armour" (เกราะสนาม) from Blender files into the game, in one step:
#   bash tools/soldier/gear/import_gear.sh <folder with soldier-man-1..3.blend, soldier-woman-1..2.blend> [work_dir]
# The .blend files are the infantry soldiers we exported from the game, reworked in Blender: the same bodies, bones and
# weights plus three new objects (Kit_01_Helmet, Kit_02_Cuirass, Kit_03_Guards) and new materials. They are read as data
# (use_scripts=False) and never copied into the repository. Steps:
#  1. read_blend.py     every .blend -> <work>/src_<name>.npz (pieces, weights, colours, the two colour textures)
#  2. gd/dump_game.gd   the game's bodies, uniforms, binds and every pose of the soldier's 26 clips -> <work>
#  3. gear.py           the outfit on the game's own uniform mesh at every level, with its gates -> <work>/gear_*.bin, .json
#  4. gd/assemble_gear.gd  godot/assets/figures/soldier[_<id>]/outfit_field_armour_<level>.res + soldier/gear_detail.png
#  5. BUILT.txt (next to this script): triangles, gates and hashes of what was built
# Needs: python3 with bpy (5.x), numpy and scipy (PYTHON=...), Godot (GODOT=..., default ~/godot-bin/godot) and an
# imported game project (bash godot/tools/kits.sh; godot --headless --path godot --import). About 40 min on 2 processes
# (JOBS=2). Environment: BODIES="base,m2" builds only those bodies; POSES=5 poses per clip for the hidden-face search;
# FROM=3 starts at that step with what the work folder already holds.
# No randomness: the same files give byte-identical meshes. After a body or uniform import (import_stage.sh) run this
# again: the outfit is built on those meshes.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
[ $# -ge 1 ] || { sed -n 2,20p "$0" >&2; exit 2; }
SRC="$(cd "$1" && pwd)"
WORK="${2:-$(mktemp -d "${TMPDIR:-/tmp}/soldier_gear.XXXXXX")}"
mkdir -p "$WORK"
WORK="$(cd "$WORK" && pwd)"
PYTHON="${PYTHON:-python3}"
GODOT="${GODOT:-$HOME/godot-bin/godot}"
FROM="${FROM:-1}"
JOBS="${JOBS:-2}"
BODIES="${BODIES:-base,m2,m3,f1,f2}"
[ -x "$GODOT" ] || { echo "no Godot binary: set GODOT" >&2; exit 2; }
"$PYTHON" -c "import bpy, numpy, scipy" > /dev/null 2>&1 || { echo "$PYTHON needs the modules bpy, numpy and scipy" >&2; exit 2; }
declare -A FILE=([base]=soldier-man-1 [m2]=soldier-man-2 [m3]=soldier-man-3 [f1]=soldier-woman-1 [f2]=soldier-woman-2)
IFS=, read -r -a IDS <<< "$BODIES"

if [ "$FROM" -le 1 ]; then
  echo "== 1. read the Blender files =="
  for b in "${IDS[@]}"; do
    "$PYTHON" -I "$HERE/read_blend.py" "$SRC/${FILE[$b]}.blend" "$WORK/src_${FILE[$b]}.npz" | tail -1
  done
fi
if [ "$FROM" -le 2 ]; then
  echo "== 2. the game's meshes and poses =="
  GEAR_WORK="$WORK" "$GODOT" --headless --path "$REPO/godot" -s "$HERE/gd/dump_game.gd" 2>&1 | grep '^dump'
fi
if [ "$FROM" -le 3 ]; then
  echo "== 3. build and gates (logs: $WORK/build_<body>.log) =="
  printf '%s\n' "${IDS[@]}" | xargs -P "$JOBS" -I{} sh -c \
    '"$0" -I "$1/gear.py" --work "$2" --body {} --poses "$3" > "$2/build_{}.log" 2>&1 || { tail -5 "$2/build_{}.log"; exit 255; }' \
    "$PYTHON" "$HERE" "$WORK" "${POSES:-5}"
  for b in "${IDS[@]}"; do grep '^\[gear\]' "$WORK/build_$b.log"; done
fi
echo "== 4. into the game =="
GEAR_WORK="$WORK" GEAR_BODIES="$BODIES" "$GODOT" --headless --path "$REPO/godot" -s "$HERE/gd/assemble_gear.gd" 2>&1 | grep ' bytes$'
"$GODOT" --headless --path "$REPO/godot" --import > "$WORK/import.log" 2>&1 || { tail -20 "$WORK/import.log"; exit 1; }
echo "== 5. record =="
"$PYTHON" -I "$HERE/gear.py" --work "$WORK" --record "$HERE/BUILT.txt" --game "$REPO/godot/assets/figures"
echo "done. Next: the outfit tests in tools/soldier/README.md"
