# tools/soldier — the infantry soldier: generator and import

The soldier is a public figure of the Godot app ("ทหารราบ (ทดลอง)" / "Infantry (preview)" in the dressing room,
`Figures` kind `builtin`). Its body is built offline in anatomical order (skeleton, then muscles, then skin) by the
deterministic generator in `generator/`, then imported into the game as baked Godot resources under
`godot/assets/figures/soldier/`. Four more bodies (two men, two women: "ทหารราบ ชาย 2/3 (ทดลอง)", "ทหารราบ หญิง 1/2
(ทดลอง)") come from the same generator (`variants.py`) and live in `godot/assets/figures/soldier_<id>/` (see
**Bodies** below). The game side is `godot/scenes/arena/soldier_figure.gd` (`SoldierFigure`).

Public CI has no generator run: the baked files are committed, and this folder is the only durable copy of the source.
Build folders (fields, renders, logs: hundreds of MB) always live outside the repository.

## Layout

| Path | What |
| --- | --- |
| `generator/` | The generator exactly as the imported stage had it: `project.godot` (a small gl_compatibility project), `src/py/*.py` (the Python pipeline), `src/gd/*.gd` + shaders (Godot assembly, renders, inspection and the viewer figure it renders with), `src/run_all.sh`; the import copies every source file under the stage's `src/` (`.py .gd .gdshader .sh .json .md .txt`, no caches) |
| `import_stage.sh [--as soldier_<id>] <stage_dir>` | One command from a finished build folder to the game: re-saves the stage's Godot files with the game's paths, syncs `generator/` from the stage (the base body only: another body's import leaves it alone unless `--source`), re-imports the game project, writes `godot/assets/figures/<target>/IMPORTED.txt`; `--as soldier_<id>` imports another body into its own folder |
| `new_stage.sh <empty_dir>` | Makes a build folder from `generator/` and fills its `ref/` with the game's generated inputs |
| `gd/import_stage.gd` | The Godot half of the import (run by `import_stage.sh` in a scratch project) |
| `gd/export_clips.gd` | Writes `clips.json` from `godot/assets/anim/humanoid.res` (the generator's pose input) |
| `bake_clips.sh` | The soldier's own clips (~15 s): `generator/src/py/clips_soldier.py` (`gait.py` + `actions.py`) makes 26 clips at S = 1 and runs their gates (foot slide on all 5 bodies, loops, joint limits, wrists, arms vs torso; falls: no pop before the thud, no bounce after it, limbs on the floor from 0.25 s after it; punches and cuts land ahead and end facing front; the aim at the shoulder; game timings, step rates), then `godot/tools/bake_anim.gd` bakes them unchanged into `godot/assets/figures/soldier/clips.res` (<= 1 MB). A failed gate bakes nothing; a failed bake or a file over 1 MB puts the old `clips.res` back. It lives here, not in `generator/`, because an import replaces `generator/` with the stage's copy. `STAGE=<build folder>` also copies the JSON to `<stage>/ref/soldier_clips.json` for `inner_posed.py` |
| `gear/` | The hard-plate outfit `field_armour` (ใหม่ 0.18): importer of the owner's reworked Blender files onto the game's own uniform meshes, its gates and record; see **Field armour** below |
| `check_names.py` | The banned-name scan of AGENTS.md rule 1 over the generator source (the data lint only covers `godot/`) |

## Requirements

- `/usr/bin/python3` with numpy, scipy, scikit-image, trimesh, fast_simplification and Pillow (the `python3` on PATH in
  the agents' containers lacks them). No randomness: two builds give byte-identical `out/data/body_*.bin`.
- Godot 4.7.1 at `~/godot-bin/godot` (the scripts take `GODOT=...`; `src/run_all.sh` names `/root/godot-bin/godot`),
  `xvfb-run` for renders, and a Thai font at `/root/.fonts/THSarabunNew*.ttf` for the captioned sheets (`sheet.py`).
- The game's generated inputs: `bash godot/tools/kits.sh` (kits, `humanoid.res`, `clips.json`); `new_stage.sh` copies
  them into the build folder's `ref/`.

## Rebuild, check, import

```bash
bash tools/soldier/new_stage.sh /tmp/soldier_build            # outside the repository
bash /tmp/soldier_build/src/run_all.sh                        # ~25 min on 4 cores (SKIP_BUILD=1 redoes Godot + renders only)
#   or only the meshes: (cd /tmp/soldier_build/src/py && /usr/bin/python3 build.py --layers 0)   # ~4 min
bash tools/soldier/import_stage.sh /tmp/soldier_build         # into godot/assets/figures/soldier + generator/
# another body (variants.py: m2 m3 f1 f2), next to the build folder: <dir>/../f1, then into soldier_f1/
VARIANT=f1 bash /tmp/soldier_build/src/run_all.sh             # ~20 min (build, measure, wound layers, posed check, Godot, renders, gates)
bash tools/soldier/import_stage.sh --as soldier_f1 /tmp/f1
```

`run_all.sh` runs `build.py` (skin, weights, correctives, export), `measure.py` (proportions), `limits_check.py`
(clips against joint limits), `inner_layers.py` (the wound layers), the Godot assembly (`out/godot/`: `assemble.gd`,
then `assemble_inner.gd`), the renders and `sheet.py` (owner sheets with Thai captions in `out/renders/`). Look at the
sheets before importing. Only the wound layers again, in a few seconds, from a folder that has `work/stage_skin.npz`,
`work/stage_weights.npz`, `out/data/skeleton.bin` and `out/data/body_hi.bin` / `body_mid.bin`:
`(cd <stage>/src/py && /usr/bin/python3 inner_layers.py) && ~/godot-bin/godot --headless --path <stage> -s res://src/gd/assemble_inner.gd`
(another body: `inner_layers.py --out <dir>/out --work <dir>/work`, about 6 minutes with the posed push).
`inner_layers.py` checks every inner vertex against the hi and mid skin it will be drawn under (exact distance to the
closest triangle) and stops the build when flesh is less than 1 mm or bone less than 2 mm deep (the flesh push under
the skin runs 4 rounds and, only while a point is still under 1 mm deep, up to 12 more: hi and mid can push a point
back and forth, as at m3's mouth corner in ใหม่ 0.14); it writes the least
depths into `out/data/inner_layers.json`, `assemble_inner.gd` stores them on the meshes (`depth_mm`) and the import
prints them in `IMPORTED.txt`. A build made before the body parts existed gets them without re-sculpting:
`(cd <stage>/src/py && /usr/bin/python3 bake_parts.py)` (byte for byte what the current `build.py` writes), then
`assemble.gd` and the two wound-layer steps. `inner_posed.py [--out DIR]` (about 3 minutes, `run_all.sh` runs it) poses
the hi skin and both layers through every 2nd frame of the soldier's clips (all 26 of `ref/soldier_clips.json` when the
stage has it: `new_stage.sh` writes it, `STAGE=<stage> bake_clips.sh` refreshes it; else the 15 humanoid clips with wrists eased as in the game; helpers driven) and measures each inner vertex against the posed skin of its own body part, skipping points a fold of
skin still covers (winding number): `out/data/inner_posed.json`, printed in `IMPORTED.txt`.

To swap in a newer stage (for example a stage-1b folder another agent built): run `import_stage.sh <that folder>` and
then the tests below. The import refuses to touch the repository when a required file is missing, Godot cannot load
the stage's files, or the source holds a banned name. The game's drivers are a port, not a copy: when the stage changed
`src/gd/soldier_figure.gd`, `src/py/correctives.py` or `src/py/rig.py`, the import prints a note, and
`git diff tools/soldier/generator` shows what to carry over into `SoldierFigure` (`helper_rule`, `shape_weights`, the
still rules).

## Tests after an import

```bash
bash godot/tests/run.sh soldier                               # tests/unit/test_soldier.gd + test_soldier_clips.gd + test_soldier_wounds.gd
bash godot/tests/run.sh figures                               # the registry
xvfb-run -a -s "-screen 0 1280x720x24" ~/godot-bin/godot --path godot --rendering-driver opengl3 --resolution 1280x720 \
  --audio-driver Dummy -s tests/render/test_soldier.gd        # in the game: budgets, foot slide, deck, arena, mission, card, English
```
Then `tests/render/test_soldier_wounds.gd` (the same way: flesh and bone in a chest wound on hi/mid with no background
through the hole, tint on lo, min unchanged, seven poses with nothing changed outside the wounds, a flank wound that
never cuts the arm in a run cycle, real hits and death in the arena) and the render suites that touch figures (`test_campaign_heroes`,
`test_arena_figures`, `test_kit_walker`, `test_dressing`, `test_dressing_palettes`, `test_hall`, `test_mission`,
`test_anim_footslide`, `test_budgets`, `test_lineup`) or simply `bash godot/tests/run.sh full`. The PNGs of `test_soldier.gd` (deck, arena, mission, hero card,
dressing room, the four levels) are the quickest look at a new body in the game. Both soldier suites also run every
other body: the unit tests check each `soldier_<id>/` folder against the same contract (its own S, no blend shapes, its
own wound layers under its own skin, the folder caps), and the render tests walk each body on the deck and in the
arena at its own S (`soldier_<id>_deck_*.png`, `_hero_*.png`, `_arena_hi.png`) and wound f1's chest
(`soldier_wound_f1_*.png`). A new body's names must fit its dressing-room button on one line at 1280 × 720 in Thai and
English (209 px at font size 19; `test_soldier.gd` measures every button, `soldier_dressing_names_<th|en>.png`); the
unit tests also read each other body's `IMPORTED.txt` for the posed bone check.

## The contract between the generator and the game

`SoldierFigure` reads only what is listed here; anything else a stage adds is ignored or reported by the unit test.

| File (`out/godot/` of a stage → `godot/assets/figures/soldier/`) | Rule |
| --- | --- |
| `rig.tscn` | root Node3D > `Skeleton3D` (that name). The 23 game bones of `godot/assets/kits/CONTRACT.md` §1 with their exact names, parents and SKRIG offsets × S, in SKRIG frames, so every clip of `humanoid.res` plays unchanged; `motion_scale` = S = stature / 1.6 (1.1125 for the 1.78 m base; every body has the base's 38 bones at the base offsets × its S ratio). Helper and face bones may follow (never between game bones). |
| helper bones | Driven by name in `mixer_applied` on hi/mid/lo: `clavicle<L/R>` (raised and pushed forward with the upper arm), `<joint>_half<L/R>` (half the turn of `<joint><L/R>`: elbow, knee, hip), a name containing `twist` under `shoulder<L/R>` (takes back half the upper-arm twist) or under `elbow<L/R>` (takes half the wrist-and-hand twist: a forearm twist helper). A helper with no rule stays at rest and `test_soldier.gd` fails with its name: add a rule to `SoldierFigure.helper_rule`. |
| face bones (ใหม่ 0.14) | `head_jaw`, `head_lipL/R`, `head_browL/R`: leaves under `head` (the `head_` prefix makes them body part 1), no clip tracks and no driver: the game moves them. `head_jaw` turns about its own +X (opens; ~1.7 mm at the lips per degree, 0-8°); the lip corners and brows move by translation in the head frame (lips ±3 / ±3 / ±2 mm, brows ±1.5 / -2.5..+4 mm, × the body's S ratio). Weighted on hi/mid only (from the `head` weight; lo/min/crowd keep it on `head`); the mandible of the wound bone layer rides `head_jaw`. `inner_posed.py` checks these ranges (`FACE_POSES`, gate G13). |
| `skin.res` | one named bind per bone (binds are matched by name) |
| `body_hi/mid/lo/min.res`, optional `body_crowd.res` | one surface each (one draw call); triangles within `SoldierFigure.BUDGET` (24k / 16k / 9k / 5k, crowd 1.5k); soles at y = 0; `min` and `crowd` skinned to the 23 game bones only (no per-frame work there); blend shapes only on hi/mid, and none at all on the other bodies (hi/mid run the helpers only); `CUSTOM1` (RGBA float) on hi/mid/lo only = face coordinates (`src/py/face.py`): eye u, eye v (the closed lid covers \|u\|, \|v\| <= 1), mouth x, mouth y (mouth corners at (±1, 0)); hi/mid carry the mouth seam (a second row of vertices 0.3 mm under the upper-lip row and a strip of triangles between them, which opens with the jaw), coded in eye u/v: upper row (16, 8), lower row (8, 16), corners (12, 12) |
| blend shapes | named `shoulder_down`, `shoulder_front`, `shoulder_up`, `elbow_flex`, `knee_flex`, `hip_flex`, `hip_ext` + `L`/`R`, driven on hi/mid from the joint angles by the formulas of `src/py/correctives.py` (`SoldierFigure.shape_weights`); a weight under 0.05 is 0. Another name fails the unit test: port its formula into `shape_weights`. |
| `soldier_skin.tres` + `src/gd/soldier_skin.gdshader` | an unshaded material that computes its own light (uniforms `sun_dir`, `sun_colour`, `ambient_colour`, `per_vertex`), no `TIME`, and no wound code or `discard` (the shared material of every soldier, min included); the game copies it to `body.gdshader` / `body_material.tres`. It has no face code either (min's shader); `src/gd/soldier_skin_face.gdshader` is the same skin plus the face (copied as `body_face.gdshader`, the shared hi/mid/lo material). The face skin and the wound skin include `src/gd/face.gdshaderinc` (copied as `face.gdshaderinc`): `face_on` (default off = the static face), the body's `face_lid_colour` (from `out/data/face.json`; `body.gdshader` has no face uniforms, so the import keeps it as the meta `face_lid_colour` of `body_material.tres`), `face_mouth_colour`, `face_teeth_colour` and the per-figure `instance uniform vec4 face_state` (lids closing 0..1, extra lower-lid raise 0..1, painted mouth open 0..1, width -1..1); it paints after the light, never discards |
| body parts | `CUSTOM0.w` of every `body_<level>.res` vertex = its body part from its dominant bone (`src/py/parts.py`: 0 torso with the clavicles, 1 head and neck, 2/3 left/right arm, 4/5 left/right leg with `hip_half`/`knee_half`); `SoldierFigure.body_part` uses the same name rules (`test_soldier_wounds.gd` checks every vertex) |
| optional `outfit_<name>_<level>.res` (ใหม่ 0.14 item 4; `build.py --outfit <name>`) | one mesh per outfit and level that replaces `body_<level>.res` when the figure wears the outfit (still one draw): one surface, the same 38 bones and binds (`min`: the 23 game bones), no blend shapes, triangles within `BUDGET` - 3 %, soles at y = 0 ± 1.5 mm, the body's own material; `CUSTOM0` = (material class, palette region, flesh 0..1, body part) and `CUSTOM1` on hi/mid/lo like the skin (the exposed head is the body's own skin, face data included). See **Outfits** below. |
| optional `src/gd/soldier_skin_wound.gdshader` + `src/gd/wound.gdshaderinc` (a pair) | the skin while wounded (the figure's own material on hi/mid/lo): the same uniforms and `skin_light()` as `soldier_skin.gdshader` plus the wound section, which lives once in `wound.gdshaderinc` (`#include "wound.gdshaderinc"`, a relative path, so the file keeps its name in the game); the game copies them to `body_wound.gdshader` / `wound.gdshaderinc`. Without the pair the figure takes no wounds |
| `out/data/rig.json` | `drivers`, `keys`, `bind_angles`, `arm_keys`: the driver constants; the import stores them in `rig.tscn` (metadata `soldier_rig`) |
| optional `inner_bone.res` + `inner_flesh.res` + `src/gd/soldier_inner.gdshader` (a set; needs the wound pair) | the wound layers (`inner_layers.py`, `assemble_inner.gd`): one surface each, bound to the binds of `skin.res`, `CUSTOM0.x` = the body part. Bone: the anatomical bone parts of `skeleton.bin` decimated per part to about 5k triangles, each part rigid on its own bone (one weight of 1; the clavicle and scapula ride `clavicle<L/R>`, the kneecap `knee_half<L/R>`), every vertex at least 2 mm under the hi and mid skin. Flesh: the sculpt decimated to 7k and inset by the fat map (3–16 mm), at least 1 mm under the hi and mid skin, weights from the hi/mid weights. Material on the inner shader (unshaded, own light, no `TIME`, includes `wound.gdshaderinc`) with the layer's values and `render_priority` 1 (drawn after the skin); meta `depth_mm` = the least depths; the game copies the shader to `inner.gdshader` |
| `clips.res` (from `bake_clips.sh`, never from a stage: `import_stage.sh` ignores a stage's clip files and keeps the base folder's `clips.res`; base folder only) | the soldier's own clips at S = 1, shared by every body (played with `motion_scale` = S): idle, walk, jog, run, turn_l/r, aim, fire, reload, punch_0..2, swing_0..2, hit_front/back/left/right, hit_heavy, die_back/fwd/spin/knees, die_min_back/fwd, tracks on the 23 game bones only (face bones stay free); metadata `kind`, `from`, `speed`, `turn`, `contact_l/r`, `events`. The figure maps requests from `kind`/`from`. Without it the figure copies the clips it uses from `humanoid.res` and eases their wrists (wrist and hand turn together, twist and bend each at most 45°, no hand position tracks) because the shared clips turn the hand up to 180° for the rigid kits' weapons, which tears a continuous skin. |

## What the game does with it

- Deck walker, arena and campaign player (`ArenaActors.player_figure`), the campaign's "normal" hero card and the
  dressing room's preview all use `SoldierFigure`. It is never the default figure and takes no colour schemes. Each
  body is its own `Figures.BUILTINS` entry (`soldier`, `soldier_m2`, `soldier_m3`, `soldier_f1`, `soldier_f2`);
  `Figures.make_builtin` sets the figure's `body_id` before `setup` (or `setup({"body": id})`), and the figure loads
  everything from `SoldierFigure.folder(id)`; an unknown id falls back to the base body.
- Clips (own `clips.res`, ใหม่ 0.14): walk / jog / run by rig speed (speed / S: walk < 2.0 <= jog < 3.6 <= run, 5 %
  hysteresis, the step phase kept) at rate = speed / (clip speed × S), so the arena's W (3 m/s) is a jog and Shift
  (5 m/s) a run; turning on the spot (A/D, mouse; player and enemy, not the deck, not min) steps `turn_l` / `turn_r` at
  yaw rate / 2.618 rad/s (clamped to 0.6–1.6×); fire = the upper body from `fire` key 0 (= `aim`) plus a 0.16 s kick; reload = the 1.6 s
  `reload` clip on the upper body over the current loop (returns 1.6; the arena's own timer is the lockout; not on min);
  punch_0..2 / swing_0..2 at rate 1.0 (shot at 0.12 / 0.18 s = the weapons' `active`); hit by the side `set_hit_from`
  gave (min: hit_front); die_back from the front, die_fwd from behind, die_spin from a side or a seeded die_knees; min
  falls with die_min_back / die_min_fwd (still from key 6). Deck speeds stay 1.61 / 4.0147 × S m/s (the old walk / run
  speed × S × 1.4: move speeds are gameplay); the own walk plays at 1.24× there, 127 steps/min. Without `clips.res`:
  idle / walk / run, `bash_*` / `thrust_*` at 1.8×, `flinch`, die_back/fwd/spin, no reload clip, deck speeds = clip
  speed × S × 1.4, as before. A/D turn it (H9 false), backwards = walk reversed, dodge = a short lean (H8).
- Levels: hi/mid helpers + correctives (the other bodies: helpers only), lo helpers only, min nothing per frame and a
  still pose within 10 frames of stopping; as the deck figure also still on lo. Rig, skin, materials, driver constants,
  S, helper rules, meshes, wound layers and wound spots are cached in static variables per body folder; the clips are
  shared. S is each rig's `motion_scale`, so playback rates and deck speeds follow each body's stature.
- The hero card lights it through `set_light` on its own material copy (`HeroLight.apply`).
- Wounds (visual only): `add_wound(bone, local_offset, radius)` cuts only the bone's body part; a hit adds one small
  seeded-random wound, death two or three larger ones, at most 8, cleared on `setup` and on the revive. Spots come
  from `body_lo` with the largest radius each takes (clear of the part seams; on a limb within 0.55 × the distance to
  the bone axis); `set_hit_from(world_dir)` puts the next hit's wounds on the side facing the attacker; three random
  numbers per wound on every level. hi/mid: the figure's own skin material on `body_wound.gdshader` cuts the skin
  (ragged edge, dark-red rim) and the wound layers show wet flesh, a thin fat band, bone and a lit deep-red cavity;
  lo: a red tint only; min: nothing, on the plain `body.gdshader`. The wound layers exist only after the first wound
  and are hidden without one (godot/docs/ARENA_SPEC.md §9.6).

## Sizes (ใหม่ 0.14: base body plus four bodies, with face coordinates)

ใหม่ 0.18: the field armour adds about 1.3 MB per body and 0.3 MB of shared texture: `soldier/` 9.9 MB (cap 10), each other
body about 4.1 MB, all five about 26.5 MB (cap 60). The cap of the other bodies went from 4 to 5 MB for it (the owner allows
6 MB, and 12 MB for the base, if a later step needs them). ใหม่ 0.17: 8.28 / 2.80 / 19.5 MB.

The base (`soldier/`): `body_hi.res` 3.74 MB and `body_mid.res` 2.49 MB (14 uncompressed-float blend shapes each),
`body_lo.res` 0.22 MB, `body_min.res` 0.09 MB, the wound layers and rig, skin, shaders and material: 6.75 MB. The other
bodies have no blend shapes: 1.48-1.50 MB each with their own wound layers and shader copies (hi about 0.58 MB, mid
0.39 MB, lo 0.22 MB, min 0.09 MB). All five: 12.7 MB, already zstd-compressed, so the APK and the Windows build each grow
by about that. `CUSTOM1` (16 bytes per vertex on hi/mid/lo) is most of the growth over 0.13 (11.0 MB); half floats would
halve it.

The owner's app target is now 3 GB, but a GitHub release file may be at most 2 GiB, so CI fails an APK above 1900 MB
(`.github/workflows/godot.yml`, `godot/docs/ARCHITECTURE.md`). `tests/unit/test_soldier.gd` holds the soldier to a
small share of that: the base folder at most 10 MB (`BASE_CAP`), each other body at most 5 MB (`VARIANT_CAP`), all
soldier folders together at most 60 MB (`ALL_CAP`, about 3 % of the ceiling). Compressed vertex attributes or fewer
shapes on mid are still the next saving for the base.

## Bodies (`variants.py`, imported into `godot/assets/figures/soldier_<id>/`)

| id | dressing room (th / en) | build | S |
| --- | --- | --- | --- |
| m2 | ทหารราบ ชาย 2 (ทดลอง) / Infantry M2 (preview) | man 1.86 m, deep brown skin, black buzz cut, broad jaw, heavy build | 1.1625 |
| m3 | ทหารราบ ชาย 3 (ทดลอง) / Infantry M3 (preview) | man 1.70 m, light skin, short brown hair, long narrow face, wiry | 1.0625 |
| f1 | ทหารราบ หญิง 1 (ทดลอง) / Infantry W1 (preview) | woman 1.60 m, light tan skin, Southeast Asian face, low bun at the back of the head (a high bun before ใหม่ 0.17), pear shape, khaki top | 1.0 |
| f2 | ทหารราบ หญิง 2 (ทดลอง) / Infantry W2 (preview) | woman 1.73 m, dark brown skin, curly hair, straight athletic build, sage top | 1.08125 |

Each is a named configuration in `generator/src/py/variants.py`; with no variant and `BODY_SHAPE=natural` every hook is
skipped, so that build still reproduces the ใหม่ 0.14-0.16 base byte for byte (checked: every `body_*.bin`, both inner layers, `skeleton.bin`, the
muscle layers and the imported Godot files; `rig.tscn` differs only in Godot's node `unique_id`). `build.py --variant
<id>` scales the whole body by k = stature / 1.78 at export (the head by k^-0.6 more, so its real size goes as
k^0.4), exports no blend shapes and writes `out/data/variant.json`; `run_all.sh` with `VARIANT=<id>` builds in
`../<id>/` next to the generator folder (`src` and `ref` linked).

Body shape (ใหม่ 0.17): `BODY_SHAPE=realistic`, the default, is `natural` plus the changes that bring the base body and
f1 closer to the owner's reference images of November 2026 (a man and a woman in A-pose, front / side / back, and head
close-ups; AI-generated pictures, only measured, never in the repository). m2, m3 and f2 are the same in `realistic`
and `natural` (their settings, skin pieces, muscle levels and head scale hash the same in both).

- Mechanism: `variants.REAL`, `variants.rl(natural, realistic)` for f1's settings, and `variants.BASE_REAL`, a small
  settings block for the base body read through `variants.cfg()` (the base is still not a variant: 1.78 m, blend
  shapes, no head scaling). `cfg()` feeds the same hooks the other bodies use: `edit_prims` (face and deep cores),
  `muscle_k` (muscle levels per group), `smooth_lowface` (cheeks and jaw) and the new `slope_pad`.
- Base: wider, squarer jaw and chin, cheeks and jaw smoothed like the other bodies, eyes 3 mm closer, nose base and
  mouth 3 mm higher, a flatter mouth, smaller ears, the skull 1 % wider; a wider neck (core half width + 5 %, depth
  - 5 to - 7 %); upper trapezius + 25 %, deltoid - 10 %, forearm - 7 %, calf + 3 %; `slope_pad`, a soft capsule from
  the side of the neck to the shoulder tip, so the shoulder line falls from the neck in one slope instead of a level
  collarbone shelf; skin colour (0.80, 0.625, 0.485), a black buzz cut that thins towards the sides and nape, darker
  brows (`mesh.SKIN_R`, `HAIR_R`, `BROW_R`).
- f1: the head 3 % smaller (`head_k` 1.035 instead of k^-0.6 = 1.066), a longer lower face, a wider and fuller mouth,
  wider nose wings, cheekbones that no longer stand out sideways, lower and darker brows, the bun low at the back of
  the head; a slimmer neck, deltoids, arms, forearms and wrists; a flatter waist seen from the side, slimmer thighs,
  the same `slope_pad`; lighter skin (0.84, 0.66, 0.52).
- The build's own gates set the limits, and none was loosened: G6 holds the base's neck girth to 42 cm, calf to 40 cm
  and head breadth to 16 cm (now 41.8 / 39.6 / 15.8 cm; the first try at + 12 % neck, + 10 % calf and + 3 % skull read
  42.2 / 40.8 / 16.1 and was taken back), and G12 holds f1's under-bust step to 1.50 cm (now 1.36; a flatter belly
  above y 1.12 m read 1.72, so her waist is only slimmer below that and at the back).
- Two robustness changes came with it. `face.mouth_seam` retries with a 9 mm and then a 12 mm cut window when the 6 mm
  one leaves the seam broken between the mouth corners (the base's flatter mouth has longer triangles on mid; the 6 mm
  try runs first, so a body that passed before builds byte for byte as before). `outfits.ROUNDS` is 10 instead of 6: the
  base's uniform needed 8 posed rounds over the new shoulders (the gate itself is unchanged: skin at most 0.5 mm above
  the cloth); `OUTFIT_RESUME=1 build.py --outfit <name>` continues a failed outfit from the rounds recorded in
  `outfit_<name>.json` instead of starting over (the base's rounds 7-8 were built that way; a from-scratch run of all 8
  rounds was not repeated).
- G6 after the change (cm): base chest 99.2, waist 83.3, hips 99.9, thigh 54.7, calf 39.6, neck 41.8, upper arm 34.5,
  forearm 28.8, wrist 17.3, head 23.5 x 15.8; f1 chest 84.6, waist 67.9, hips 95.6, thigh 50.2, calf 34.3, neck 30.3,
  upper arm 24.7, forearm 21.6, wrist 15.0, head 21.4 x 14.6 (the tables further down are the ใหม่ 0.14 values).
- Uniforms rebuilt for both bodies: base 8 rounds, posed 0.50 / 0.48 mm; f1 4
  rounds, posed within 0.50 mm. Wound layers rebuilt and pushed for both; the base has one flesh point (back of the
  neck, `die_knees`) where linear skinning turns the depth against the skin, 1.37 mm, reported apart as before.
- **Open in ใหม่ 0.17 (not fixed): the base's chest wound spot.** `tests/render/test_soldier_wounds.gd` fails three
  checks ("hi: bone shows through the flesh (0 px)", the hi close-up, and mid). The game takes the 5.5 cm chest spot
  from `body_lo.res`: a vertex the chest bone holds at 0.8 or more, at least 8.4 cm from the neck's part seam. With
  the new body no lo vertex beside the sternum qualifies (the best there, x 2.7 cm, has room for 5.0 cm), so the spot is
  the one at x 6.8 cm (room 5.8 cm), over the pectoral, where the ribs lie too deep to show; flesh, rim and cavity
  still draw, and hits and deaths in the arena are not affected by the test's fixed spot. It is the problem ใหม่ 0.14
  solved with `BASE_LOD_SPOTS`, which needs new values for this body: trials on the lo level alone
  (`build.py --from export --layers 0`, 33 s each) gave a 5.59 cm spot at x 4.6 cm, y 1.402 m with
  `((±0.050, 1.400, 0.108), (0.012, 0.010, 0.030), 0.9)`, and 5.60 cm at x 4.2 cm with the current centre moved 2 mm
  back (z 0.108); a spot lowered to y 1.392 lost every 5.5 cm spot. Whether bone then shows was not rendered. Changing the lo level means
  rebuilding the uniform's lo from it (`OUTFIT_RESUME`, two rounds) and importing again; that was not done here.
- What it cannot reach is listed in the Thai note of ใหม่ 0.17 (`web/`): the shoulder joints stay where the 23-bone
  game rig puts them (about 2-3 cm further out per side than the references), limb lengths and joint heights are the
  rig's, and skin, hair and face detail are vertex colours on a 24k-triangle mesh, not textures.

Body shape (ใหม่ 0.14): `BODY_SHAPE=natural` (the default until ใหม่ 0.16) lowers and slopes the shoulder line (the trapezius falls
from the neck to the shoulder point, the shoulder top carries less fat and a lower acromion mark, the deltoid is thin
over the acromion and fullest lower down) and gives the arms, forearms and calves a modest gain (about 95-98% of the
male reference below, inside the G6 ranges) and the upper back a little more fill. The pectoral keeps its 21ae37c
shape and skin weights (Mini asked for no chest change; a fuller pectoral had moved upper-chest skin weight to the
collarbone and shrunk the base's chest wound spot to 5.0 cm, the game needs 5.5). The other bodies take it through
their own muscle and fat levels, so m2 stays the heaviest and m3 the leanest. f1 and f2 keep their old
forearm-to-upper-arm proportion (as in the female references: `farm` 0.76 -> 0.66 and 0.86 -> 0.80), and their mid
level (f2: hi and mid) keeps more vertices along the top's edges (`lod_band`, for G11; f1 also has `lod_spots` for the
back strap corner on mid, the bun and the upper back midline on min, for G11, G4 and G3). The base's lo level keeps a
few more vertices beside the sternum just above the chest/spine weight boundary (`BASE_LOD_SPOTS`): the game takes its
chest wound spot from lo, and the new shoulders had moved that spot 1 cm out, over the pectoral, where the ribs lie
26 mm deep and barely show in the wound (now 5.2 cm from the centre line; 21ae37c: 4.9 cm). G6 in cm (real size), 21ae37c -> now
(the chest girth also takes in the fuller upper back):

| body | chest | neck | upper arm | forearm | calf |
| --- | --- | --- | --- | --- | --- |
| base | 96.6 -> 99.1 | 40.0 -> 39.6 | 32.6 -> 34.5 | 27.5 -> 29.7 | 36.8 -> 39.2 |
| m2 | 106.0 -> 108.8 | 44.6 -> 43.5 | 37.0 -> 39.4 | 30.9 -> 33.5 | 40.8 -> 43.5 |
| m3 | 88.1 -> 90.1 | 36.0 -> 35.6 | 28.0 -> 29.4 | 24.0 -> 25.5 | 32.4 -> 34.2 |
| f1 | 84.0 -> 84.8 | 31.5 -> 30.9 | 24.6 -> 25.5 | 22.1 -> 22.6 | 32.4 -> 34.3 |
| f2 | 87.6 -> 88.8 | 33.7 -> 32.9 | 27.7 -> 29.1 | 24.6 -> 25.7 | 35.6 -> 37.8 |

Waist, hips and thighs are unchanged. Front shoulder line, 14 cm from the centre: 1.7-2.6 cm lower on the five
bodies in the bind pose (base 1.514 -> 1.488 m, f1 1.504 -> 1.487 m in the base frame) and 1.8-2.4 cm lower arms down
(base, m2, m3, f2); the top of the shoulders is narrower
(half width at 1.51 m: base 0.163 -> 0.079 m, the others 0.12-0.15 -> 0.07-0.08 m).

G12 (the female bust gate, `vgates.py`) reads the front profile at |x| = 8 cm as the frontmost skin vertex in 2 mm
bins; it now takes a running median of 5 bins (computed 2 bins past each end, so the lowest reading at y 1.16 m is no
longer one vertex). A one-way slope keeps its exact values, so a real under-bust step still counts in full; the limit
stays 1.50 cm. f1's natural build: 1.46 cm (21ae37c: 1.46); her earlier natural builds read 1.51-1.53 cm unsmoothed
from a surface within 0.2 mm of the old one, and 1.43 cm with the median.

The old bodies stay buildable (Mini asked to keep them): `BODY_SHAPE=original` builds every body as it was at 21ae37c,
and `BODY_SHAPE=natural` builds the base and f1 as they were in ใหม่ 0.14-0.16.

```bash
BODY_SHAPE=original bash /tmp/soldier_build/src/run_all.sh               # the base
BODY_SHAPE=original VARIANT=f1 bash /tmp/soldier_build/src/run_all.sh    # or m2, m3, f2
```

Then import as usual (`import_stage.sh`, `--as soldier_<id>` for the others). Checked byte for byte against the
21ae37c builds: the base and f1 in every mesh, skeleton, muscle-layer and face file of `out/data` (f1 through the whole
run: wound layers too, the reports differ only in their timings, and its import changed no mesh); for every body a
hash of everything the shape touches (the body's settings, the muscle list, the skin pieces, the fat maps and the
built muscle fibres) matches 21ae37c (checked again after the pectoral went back to its 21ae37c values).
`variants.py` reads it (`SHAPE`, `shp(original, natural)`) in every step, so set it for the whole run. The skeleton,
bind pose, height, head, face, hands and feet are the same in both, so beyond about 14 cm from the centre the shoulder
top stays 1.4-3.7 cm above the male reference in the bind pose (the collarbone and acromion set that floor), and the
women keep the men's shoulder width scaled to their height (about a quarter wider across the deltoids than the female
reference); both need a skeleton change.

Proportion references, only measured and compared (no geometry copied, never in the repository), all licensed
CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/):

- "Male Base Model" by gome70, https://sketchfab.com/3d-models/male-base-model-c613f570ecda43628018e78ef932b89d
  (male girths and shoulder line)
- "Female torso" by Jesscocoh, https://sketchfab.com/3d-models/female-torso-4841be485ab344d9a9a03e3355a955bf
  (female torso and shoulder line)
- "Woman muscles" by wernium, https://sketchfab.com/3d-models/woman-muscles-a4c420a96a3d4932893237f63edf1ac4
  (female shoulder and arm masses, rescaled to our height)
- "Male Full Body Ecorche" by Diego Luján García,
  https://sketchfab.com/3d-models/male-full-body-ecorche-ab11ebff89224f03bd75efede1164cf6 (muscle shapes)

Wound layers of a body: `inner_layers.py` reads `variant.json`, insets the flesh by that body's own fat map (computed
before the head warp) plus the thickness of its pad pieces (breasts, slope pads, infraclavicular fat: up to 40 mm;
`FAT_HI_V`), scales it by k, checks it under the hi and mid skin like the base, then moves every flesh vertex that pokes
out of the posed hi skin in any clip frame (`inner_posed.push_posed`: each such frame is a linear constraint on the
move, solved by repeated projection, never through the other side of a thin part such as an ear). Since ใหม่ 0.14 every
body, the base included, is pushed and checked this way against the soldier's own 26 clips (`ref/soldier_clips.json`,
every 2nd frame) and the face poses (`FACE_POSES`); the flesh push runs up to three passes, each with a fresh 30 mm cap,
for the few armpit points that different clips pull in different directions. The posed check must then show no flesh
above the skin at the chest front and the hips, and at most 0.5 mm elsewhere; the armpit points where linear skinning
turns the depth against the skin cannot be fixed by moving the flesh and are reported apart (the earlier base had 2
vertices up to 0.86 mm). A point still more than 0.5 mm out after the passes, in a frame where skinning does not turn
its depth against the skin, gets one more set of rounds that leaves the turned frames out (`inner_posed.still_out`,
`push_posed(only=..., skip_inverted=True)`; a body without such a point builds exactly as before: f2 had one, behind
the right armpit in `run`). The inner layers are drawn only inside a wound of the same body part, and the armpit
has no wound spot. Rigid bone pieces (shoulder blade, collarbone) can come up through the skin by 17-20 mm in the
widest arm swings on every body; they too are drawn only inside a wound, but the inner shader also draws bone in a
ring just outside the hole (out to about 1.2-1.5 times the wound radius), so bone above the skin there shows over
unbroken skin while a wounded figure runs or punches. Posed bone at the chest front and the hips is therefore gated
on every body at no more than the base body + 0.5 mm (`inner_posed.py`: `BONE_BASE_MM` 0.817 / 6.332 mm, from the base
report of ใหม่ 0.14; `BONE_OVER_MM`), and `inner_layers.py` first pushes the rigid bone vertices of those two regions
that come up further than `BONE_PUSH_MM` (0.817 / 6.332 mm = the stage-1c base - 0.1 mm, fixed) in any clip frame down
in the bind pose (`inner_posed.push_bone`, the same solver as the flesh, at most 10 mm, still at least 2.5 mm under
the hi and mid skin; base 5 vertices up to 5.4 mm, m2 1 up to 0.7 mm, m3 7 up to 5.6 mm, f1 3 up to 4.7 mm, f2 8 up to
7.3 mm). Posed bone, chest front / hips / worst (mm): base 0.82 / 6.33 / 17.84, m2 0.82 / 1.11 / 17.50, m3 0.82 / 6.33 /
19.52, f1 0.82 / 0.95 / 19.29, f2 0.82 / 6.33 / 19.73 (printed in `IMPORTED.txt`; the worst values are the shoulder
blade in the widest swings and punches). The same check also runs the face poses: the head part's flesh and bone stay
under the skin with the jaw open 8° (the mandible pieces ride `head_jaw`), and gate G13 (`inner_posed.face_gate`)
checks the face itself (README contract rows above).

Stage 1c's abdominal grooves and navel also get a little vertex shade (`mesh.colours`: `CAV_K`, on lo `FAR_K`), because
the game's top light gives a vertical groove almost no shading.

The shorts are vertex paint only (`mesh.colours`, `OLIVE` / `SHORTS_TOP` / `SHORTS_HEM`): a placeholder until the
uniform exists. Their edges fade over 16–22 mm because the hi mesh's triangles are about 15 mm wide there, and a
sharper edge breaks into a zigzag.

## Outfits (ใหม่ 0.14 item 4: `outfits.py`, `garments.py`, `outfit_posed.py`)

Training shorts stay the default (no `--outfit`: the build is byte for byte as before). An outfit is built from a
finished body build (its `out/data/body_<level>.bin` and `work/stage_skin.npz` + `stage_weights.npz`), in seconds per
level plus the posed gate (~5 min):

```bash
(cd <stage>/src/py && /usr/bin/python3 build.py --outfit uniform [--variant f1] --out <stage>/out --work <stage>/work)
(cd <stage> && ONLY=outfits ~/godot-bin/godot --headless --path . -s res://src/gd/assemble.gd)   # only the outfit meshes
bash tools/soldier/import_stage.sh [--as soldier_f1] <stage>      # OUTFITS="uniform heavy" picks; default: every outfit built
OUTFITS="uniform heavy" bash <stage>/src/run_all.sh                # or the whole stage, outfits included (VARIANT=... too)
```

- `outfits.py` is the registry (`OUTFITS`: label, English label, builder module), the material classes `CLS` (0 skin,
  1 cloth, 2 leather, 3 webbing, 4 sole, 5 plate, 6 undersuit, 7 hair, 8 metal) and palette regions `REG` (0 skin,
  1 shirt, 2 trousers, 3 webbing, 4 boots, 5 sole, 6 hardware, 7 hair, 8-11 kept for armour), the default colours
  (`PALETTE`), the gates and the driver (`build`). The skin shaders light by class (`mat_gloss` in
  `soldier_skin*.gdshader`: rim and gloss per class, per pixel only; class 0 lights exactly as before, so the bare
  bodies look the same and `min` gains no per-pixel work).
- Field uniform (`garments.py`, "ชุดสนาม / Field uniform"): the body's own level mesh is cut along the collar (open V)
  and the cuffs (`cut_along`); the head, neck and hands stay the body's skin (face coordinates, face-bone weights and
  the mouth seam unchanged); the covered part is lifted into cloth (a membrane over the grooves, at most 12 mm, 25 mm
  on the feet; 3.5 mm cloth plus ease: 1.5 mm torso, 3 mm sleeves, 4 mm trousers) and decimated again with its hem
  vertices locked, so the freed triangles go to the garment; the hem is a strip from the skin to the cloth edge (cloth
  colour on its own vertices); boot top and sole top are `cut_along` + `band_rows` lines with the steps on them
  (trousers bloused 14 mm over a 7 mm boot, a 4 mm sole lip, the boot bottom 0.8 mm under the bare sole); belt (a
  ring), buckle and four pouches with flaps (min: none) are separate closed pieces whose weights follow the cloth under
  them. Where linear skinning turns a lifted layer into the skin (armpit, front armpit fold, crotch, front groin fold)
  the cloth is a copy of the bare skin (same triangles, same weights) 0.4 mm above it, growing back to 3.5 mm at the
  zone's edge; the flat bare sole is copied the same way. A body whose posed gate still fails gets local fixes and is
  rebuilt (at most 6 rounds): ease at each failing spot first, a thin copy zone where that does not help or next to a
  thin zone; `outfit_<name>.json` lists them (`extra_ease`, `extra_thin`), and the rounds are deterministic.
- Gates (stop the build): closed pieces after welding coincident vertices (body genus 0, belt genus 1), triangles
  within `BUDGET` - 3 %, mirror symmetry (≤ 0.5 mm), soles at y = 0 ± 1.5 mm, `CUSTOM0` classes/regions known, `min` on
  the 23 game bones; posed (`outfit_posed.py`, every 2nd frame of the 26 soldier clips on hi, every 4th on mid): no bare
  skin of the covered parts (farther than 20 mm from a hem) above the cloth of its own body part by more than 0.5 mm
  (folds that still cover a point are skipped, as in `inner_posed.py`), and belt, buckle and pouches at most 3 / 3 /
  10 mm inside the torso cloth. So the wound layers (flesh at least 1 mm under the bare skin) stay under the cloth.
- `out/data/outfit_<name>.json` holds every number; the import prints the levels, gates and posed results in
  `IMPORTED.txt`. Sheets: `vrender.gd` with `OUTFIT=<name>` (and `STRIP=out/data/outfit_strip.json`, `WHAT="main lod
  strip"`), then `sheet.py --outfit <name> --bodies base=<dir>,f1=<dir> --out <dir>`.
- Sizes: about 1.25 MB per outfit and body (hi 0.57, mid 0.38, lo 0.22, min 0.08 MB).


### Field armour (ใหม่ 0.18: `gear/`, outfit `field_armour`, "เกราะสนาม / Field armour")

The five infantry soldiers we exported as `.blend` files came back from the owner with a helmet, chest plates, limb
guards, gloves, camouflage and wear. They were the same bodies: compared with the files we sent, every piece has our
triangles and weights and (the shirt aside) our positions within 0.005 mm, the shirt only moved in under the plates (at most
28 mm); 36 of the 38 bones are there (the two heel leaves got lost, the outfit uses the game's own binds). Everything new
is in three objects (`Kit_01_Helmet`, `Kit_02_Cuirass`, `Kit_03_Guards`) and in the materials. So the outfit is not built by the
generator: it is the game's own `outfit_uniform_<level>.res` with new colours plus the plates, one mesh per level.

```bash
bash tools/soldier/gear/import_gear.sh <folder with soldier-man-1..3.blend, soldier-woman-1..2.blend> [work_dir]
FROM=3 BODIES=f1 bash tools/soldier/gear/import_gear.sh <folder> <work_dir>     # one body again, inputs already read
```

Needs `python3` with `bpy` 5.x, numpy and scipy (not the generator's `/usr/bin/python3`), Godot and an imported game
project. The `.blend` files are data (opened with `use_scripts=False`) and stay out of the repository. No randomness.
Run it again after importing a body or its uniform: `import_stage.sh` keeps the armour files but cannot rebuild them.

| File | What |
| --- | --- |
| `import_gear.sh` | All steps; writes `BUILT.txt` (triangles, gates, posed numbers, hashes per body) |
| `read_blend.py` | A `.blend` -> `.npz`: pieces, weights by bone name, corner normals and colours, material tints, the two colour textures |
| `gd/dump_game.gd` | The game's meshes and binds, and the skinning matrices of every second frame of the 26 clips from the real `SoldierFigure` (helper bones driven) |
| `gear.py` | Builds and gates the four levels of each body |
| `gd/assemble_gear.gd` | `outfit_field_armour_<level>.res` in each body's folder, `gear_detail.png` in the base folder |

What `gear.py` does, per body and level:

- **Colours**: the uniform's folds and shading kept (colour / palette), times the file's material tints (tan shirt,
  trousers, webbing, brown boots, brass buckle), 18 % brighter because the game's light is darker than the preview's, the
  camouflage 40 % stronger and the steel half as blue for the same reason. Face
  and hair take the file's painted colours vertex by vertex; the hands become gloves (class 3, new region 12 `gloves`).
  The two tiling textures of the file (camouflage weave, plate wear) become one 512 px two-channel `gear_detail.png` for
  hi/mid (box UVs in the bind pose, the file's scale: 0.55 m cloth, 0.33 m plates); lo/min get the pattern in their
  vertex colours.
- **Plates**: each closed piece gets a class (5 plate, 6 liner, 8 metal, 3 webbing, 2 leather) and region (8 plate, 9 trim,
  10 liner, 6 hardware). Every piece in the files is a stack of polygon rings (`Loft`), so the lower levels take fewer
  points per ring and fewer rings instead of a generic decimation; small parts drop out by size (`KEEP`); right-hand
  pieces are the mirrored left ones. Rivets become six-triangle domes.
- **Changes to the files, on purpose**: the badges on helmet and chest are left out (AGENTS.md rule 1) and a plain chevron takes
  their place; three hairline straps on the backpack are dropped (they were almost inside it); the
  forearm plates end 3.4 cm further from the elbow; boot shafts, tongues and laces take the boot's own weights (in the files
  they were rigid on the foot and left the shin when the toes pointed); the back of the knee strap is 12 mm wider and follows the trousers
  the same way (rigid, the hollow of the knee came through it); the lower half of the chin strap runs under the chin
  instead of through it and follows the jaw. 17 boxes per body whose bevels cross in the file (chest panel, knee liners,
  boot tongues, pouch flaps, ear cups) are made convex (`uncross`): Blender draws both sides, the game one, so their ends were
  open and the four-sided boxes of the lower levels stood inside out.
- **Pattern on domes**: helmet and shoulder plates unroll their wear pattern from the crown (`dome_uv`); box coordinates
  left square patches on them.
- **Cloth under plates**: the file's own pressed shirt, then every cloth point, edge middle and triangle middle that comes
  out over a plate (the level's own, coarser plate) of its own body part in the bind pose or in the sampled poses pushes its
  corners under it, in up to five rounds: at most 32 mm, 48 mm on the trousers, 12 mm under a shoulder plate, 10 mm on a
  boot, nothing at a hem on skin or glove. The cloth around slopes in, so a strap cinches it; triangles that fold over there
  are turned to face out.
- **Hidden faces**: rays from every triangle in the bind pose and 5 poses of each clip decide what can be seen from outside
  (back faces do not hide, as in the game); the rest is dropped and spare budget goes back to the neighbours of what is
  seen. The face and the mouth seam are never dropped. The cut is then checked in two sets of poses that were not used,
  and what shows there is put back. On hi/mid, where a dead soldier falls by physics, 48 fixed limp poses inside the
  ragdoll's joint limits (`dump_game.gd`, no physics, always the same) are searched too: the clips alone left a hole on
  the shoulder plate of a fallen soldier.
- **Hair under the helmet**: head and hair points outside the helmet of the level go 4 mm under it, below its rim they taper
  to the nape (f1's bun came 26 mm out through the back of the helmet in the file; the others needed nothing on hi). Hair
  and helmet both ride the `head` bone, so it holds in every clip.
- **Gates** (a failed one stops the import): triangles <= budget - 3 %, soles y = 0 +- 1.5 mm, `CUSTOM0` known, weights sum to
  1, `min` on the 23 game bones, the mouth seam whole, every piece closed and right side out before the hidden faces go, at
  most 60 cut triangles seen in the unused poses (before they are put back). Posed (instead of the uniform's 0.5 mm skin gate, which the
  cloth underneath already passed): in every 6th frame of all clips no hard plate has more than 12 % of its outside
  under the cloth of its own body part (the shirt bunches over the collar when the arms go up to aim), and a face away
  from the edge never more than 8 mm, the helmet 25 mm (`BUILT.txt` has the numbers: 0-7 mm at worst per body, and 21 mm
  at the back of f1's helmet when the head goes right back in `die_spin`). Not a gate, only reported: arms go into the chest
  plates in some clips (at most 7.5 cm, m2 in `die_spin`), because the clips were made for the bare body.
- Symmetry: the cloth and the paired plates are mirrored exactly; rank bars, radio and aerials are one-sided in the files.
- Which pieces a level leaves out is decided by their size relative to the body's own helmet (`HELMET`), so every body keeps
  the same kit; limits in metres once took the boot shafts off the smallest body at min.
- Sizes: see `BUILT.txt`; about 1.3 MB per body, 7 MB in all with the 0.3 MB texture.
- Tests: `bash godot/tests/run.sh soldier`, then `tests/render/test_soldier_outfit.gd` (levels, dents and cloth wounds, 14
  posed pictures per body without a gap, every body and level drawn with the backs of the faces in white so that a hole
  or an inside-out piece shows, dressing room, arena, deck, mission, hero card) and the dressing-room flow.

### Status (ใหม่ 0.16, 2026-11-26) and next steps

- The field uniform is imported for all five bodies: `soldier` (base), `soldier_m2`, `soldier_m3`, `soldier_f1` and
  `soldier_f2`; every gate passes. f1 had none in 0.15 (it fell back to training shorts); two problems at `min`:
  1. f1's own `min` body LOD was lopsided: a midline vertex at about (0.0008, 1.580, -0.068) had no mirror partner
     (1.6 mm). Cause: `variants.cut_garments` projects the vertices that the garment/hairline cuts moved back onto the
     sculpt (`to_surface`, along the normal of the nearest sculpt vertex); near the midline that normal leans sideways,
     so a seam vertex (x = 0, its own mirror) left the midline. Fix: `cut_garments(..., keep_mid=True)` (used for `min`
     only) puts the seam vertices that were on x = 0 before the projection back on x = 0. f1 `min` is now symmetric
     (mirror max 0.000 mm); f1's hi/mid/lo body files did not change. It changes nothing on the other bodies: m2, m3
     and f2 rebuilt with it give the same `body_*.bin` byte for byte at every level, and the base body never calls
     `cut_garments`. It is on for `min` only, so no hi/mid/lo file changes; those levels keep their small (< 0.3 mm)
     seam offsets, inside the 0.5 mm gate.
  2. After `cut_bare` the collar hem at the back of the neck was lopsided (one hem vertex 0.49 mm off its mirror, one at
     x = +0.05 mm with no partner), and the cloth (decimated on the left half, then mirrored) lost those hem vertices.
     This came from item 1: with the `keep_mid` body, f1's hem is symmetric at every level (the f1 build logged no
     `hem:` line). `garments.sym_hem()` stays before the cloth as a guard (an unpaired hem vertex within 0.1 mm of the
     midline goes to x = 0; an unpaired right vertex goes to the mirror of the nearest unpaired left one, within 1 mm).
     It returns the same array when every hem vertex has a mirror within 1e-9 m, which holds for all five bodies at
     every level (checked; the hem comes from the collar and cuff fields only, not from a round's ease/thin fixes, so it
     holds in every round), so no output depends on it. No gate was loosened. f1's uniform needed all 6 posed rounds (6
     extra ease spots, 9 thin zones; the others passed in 4-5): posed 0.50 / 0.50 mm, gear 1.4 / 1.3 mm. It passed on
     the last allowed round (rounds 3-4 failed on a pouch 12.2 / 11.8 mm into the cloth, limit 10 mm), so there is
     little headroom: rebuild and check f1's uniform after any change to the f1 body.
- Do not fill midline gaps by closing boundary chains "vertex -> seam vertex -> its mirror": that also closes real hem
  points on the midline (the V-neck tip, the back of the neck) and broke the `closed` gate on every level of base and f2.
- Next: outfit colours from the dressing-room palettes;
  scorch and blood on cloth around wounds; an export to .glb/.fbx (skeleton, weights, vertex colours, clips) so the
  figures open in Blender and import into Roblox Studio (use `mid`: Roblox takes at most about 20,000 triangles per
  mesh).
