#!/usr/bin/env bash
# Rebuilds Hellwave's player, weapon, turret and monster models (IQM) from the LibreQuake sources into progs/.
#
#   LQ=/path/to/LibreQuake TOOLS=/path/to/qs-tools/blender progs/src/build-models.sh
#
# Needs Blender 5.x. The exporters are in the qs-tools repository (blender/README.md explains every option).
#
# progs/src/grips/*.json place a weapon in the hand: where it sits in the space of the player's `tag_weapon`
# (or `tag_axe`). They started as the output of qs-tools' fit_grip.py (the world model fitted onto the gun that is
# built into the LibreQuake player, `grip --scale 0.66`: the world models are too big for a hand at their own size) and are
# meant to be adjusted by hand: translation, rotation in degrees, scale.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LQ="${LQ:-$here/../../../../../LibreQuake}"
TOOLS="${TOOLS:-$here/../../../../../tools/qs-tools/blender}"
progs="$here/.."
sources="$LQ/lq1/progs/src"

run() {
  blender -b "$1" --python-exit-code 1 --python "$TOOLS/$2" -- "${@:3}"
}

# The player: the built-in gun, axe and flash are cut out, their bones are the tags the weapons hang on. The axe has a holster
# on the back (`tag_axe_back`, a tag on `spine1` that the rig does not have) for while a gun is in the hand. The rig's gun and axe
# bones are root bones; they are put under `spine1`, like the arms, so that the weapons follow when the game bends the spine. The rig's own
# `flash` bone is not a tag: every weapon model has its muzzle tag, and the engine looks at the player's own first.
run "$sources/player.mdl.blend" export_iqm.py \
  --output "$progs/player.iqm" --frames "$LQ/qcsrc/player.qc" --loop stand,axstnd,axrun,rockrun \
  --normals smooth --material-prefix progs/ \
  --strip-groups playergun,playeraxe,flash \
  --tag playergun=tag_weapon --tag playeraxe=tag_axe \
  --reparent playergun=spine1 --reparent playeraxe=spine1 \
  --tag-on spine1:tag_axe_back=-9,-1,10,50,0,0 \
  --colormap "$LQ/lq1/gfx/palette.lmp"

# The weapons: a model name, the LibreQuake world model it is made from, and whether it has a muzzle.
weapon() {
  local name="$1" source="$2"
  shift 2
  run "$sources/$source.mdl.blend" export_attachment.py \
    --output "$progs/$name.iqm" --grip "$here/grips/$name.json" --normals smooth --material-prefix progs/ "$@"
}

weapon p_shot1 g_shot1 --tag-muzzle tag_flash   # shotgun
weapon p_shot  g_shot  --tag-muzzle tag_flash   # super shotgun
weapon p_nail  g_nail  --tag-muzzle tag_flash   # nailgun
weapon p_nail2 g_nail2 --tag-muzzle tag_flash   # super nailgun
weapon p_rock  g_rock  --tag-muzzle tag_flash   # grenade launcher
weapon p_rock2 g_rock2 --tag-muzzle tag_flash   # rocket launcher
weapon p_light g_light --tag-muzzle tag_flash   # thunderbolt
weapon p_axe   g_axe                            # axe

# The first-person weapons. Frames are the MDL's (0 is the idle pose, the next ones a shot), so the game's `weaponframe` drives them unchanged.
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# A LibreQuake view model without a rig is animated with shape keys, which IQM cannot store (a recoil, the barrels of the nailgun, a mesh muzzle
# flash). `bake_shape_keys.py` turns the rigid motion of its pieces into bones and checks it; the flashes are cut out (the game puts a sprite on the
# barrel's `tag_flash`).
#   name, source, frames, muzzle (x,y,z in model space), the groups to strip (the flashes), then options of bake_shape_keys.py
shapekey_viewmodel() {
  local name="$1" source="$2" frames="$3" tag="$4" strip="$5"
  shift 5
  run "$sources/$source.mdl.blend" bake_shape_keys.py --output "$work/$name.blend" --last-frame "$frames" "$@"
  run "$work/$name.blend" export_iqm.py \
    --output "$progs/$name.iqm" --normals smooth --material-prefix progs/ --sequence-name fire --last-frame "$frames" \
    --tag-on "gun:tag_flash=$tag" --strip-groups "$strip"
}

shapekey_viewmodel v_shot  v_shot  8 23,0,-8.63   flame          --drop-key flame                    # shotgun: the muzzle is the front of the barrel
shapekey_viewmodel v_shot2 v_shot2 8 17.5,0,-8.18 flame1,flame2  --drop-key flame1 --drop-key flame2   # super shotgun: between the two barrels
shapekey_viewmodel v_rock  v_rock  8 29,0,-12.15  fire           --drop-key fire --max-error 0.6        # grenade launcher: its recoil turns the whole gun by a lot, a bone is off by half a unit at the worst frame
shapekey_viewmodel v_rock2 v_rock2 7 45,0,-15.8   flame          --drop-key flame                    # rocket launcher: no recoil, only the flash (the object is moved and turned a little: the muzzle is in world space)
# nailgun: the barrels move in pieces (one bone each), two flashes at the two barrels, one muzzle between them
shapekey_viewmodel v_nail  v_nail  9 38,0,-13.87  fire1,fire2    --split --drop-key fire1 --drop-key fire2
# thunderbolt: the claws are pieces too; the glow between them is the muzzle
shapekey_viewmodel v_light v_light 5 22.2,0,-11.72 flame1,flame2 --split --drop-key flame1 --drop-key flame2
# super nailgun: has a rig (the spinning barrel) and a shape-key recoil on top; both are fitted, the rig is replaced
shapekey_viewmodel v_nail2 v_nail2 9 43,0,-16.1   flameH,flameL,flameOFF,flame --mesh v_nail2.001 --split --drop-key flameH --drop-key flameL --drop-key flameOFF --drop-group flame

# The axe has a rig (arm and hand) and no shape keys: it exports as it is.
run "$sources/v_axe.mdl.blend" export_iqm.py --output "$progs/v_axe.iqm" --normals smooth --material-prefix progs/ --sequence-name swing --last-frame 10

# The turret, a Super Nailgun on a tripod: build-turret.py makes its parts from the world model, which is closed all around (the first-person one
# lacks a strip below the barrels). The barrels spin while it shoots (`fire`, 24 frames, FIRE_FRAMES in build-turret.py). The base wears the skin
# of the gun. The ghosts of the preview are both parts in one, painted green and red.
turret_part() {
  local part="$1" output="$2"
  shift 2
  blender -b "$sources/g_nail2.mdl.blend" --python-exit-code 1 --python "$here/build-turret.py" -- --part "$part" --output "$work/$output.blend" "$@"
}

turret_part gun turret_gun
{ echo idle; for ((i = 1; i <= 24; i++)); do echo "fire$i"; done; } > "$work/turret_gun.frames"
run "$work/turret_gun.blend" export_iqm.py --output "$progs/turret_gun.iqm" --normals smooth --material-prefix progs/ \
  --frames "$work/turret_gun.frames" --loop fire --fps 20 --tag-on gun:tag_flash=16.6,0,0

turret_part base turret_base
run "$work/turret_base.blend" export_attachment.py --output "$progs/turret_base.iqm" --normals smooth --material-prefix progs/

turret_ghost() {
  turret_part ghost "$1" --tint "$2" --skin "$work/$1.png"
  run "$work/$1.blend" export_attachment.py --output "$progs/$1.iqm" --normals smooth --material-prefix progs/
}

turret_ghost turret_ghost         0.35,1,0.4
turret_ghost turret_ghost_blocked 1,0.25,0.2

# The monsters. Game code drives them by frame number (the `$frame` lines of their QuakeC), so every export is checked against
# LibreQuake's current MDL of the same monster, frame by frame (check_mdl.py): a frame range off by one plays every animation a pose
# late and fails here. `--glow` keeps the pixels the engine draws unlit on an MDL (the enforcer's and the ogre's lights) unlit.
#   name, the `$frame` file in qcsrc/monsters, the looping animations, the --tolerance of the check (units beyond the MDL's quantization),
#   then options of export_iqm.py, then `--` and options of check_mdl.py
monster() {
  local name="$1" frames="$2" loops="$3" tolerance="$4"
  shift 4
  local export_options=() check_options=()
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do export_options+=("$1"); shift; done
  [ $# -gt 0 ] && shift
  check_options=("$@")
  run "$sources/$name.mdl.blend" export_iqm.py \
    --output "$progs/$name.iqm" --frames "$LQ/qcsrc/monsters/$frames.qc" --loop "$loops" \
    --normals smooth --material-prefix progs/ --glow "$LQ/lq1/gfx/palette.lmp" "${export_options[@]}"
  python3 -I "$TOOLS/check_mdl.py" "$progs/$name.iqm" "$LQ/lq1/progs/$name.mdl" --tolerance "$tolerance" "${check_options[@]}"
}

monster soldier  grunt      stand,run,prowl     1.0
monster dog      rottweiler stand,walk,run      1.0
monster knight   knight     stand,walk,runb     1.0
monster wizard   scrag      hover,fly           1.0   # its skin is not palette-exact (truecolor): no glow, and the exporter says so
# The key ranges of these start a frame before the first `$frame`.
# LibreQuake's zombie.mdl carries 52 frames past the 198 of its animations (an export to Blender's default end, 250): they are not compared.
monster zombie   zombie     stand,walk,run      1.0   --first-frame 1 --last-frame 198 -- --mdl-frames 198
monster hknight  hellknight stand,walk,run      1.0   --first-frame 1 --last-frame 166
monster ogre     ogre       stand,walk,run      1.0   --first-frame 1 --last-frame 147
# The enforcer's rig uses dual quaternion skinning ("preserve volume"); the engine blends linearly, which moves vertices by up to
# 2.4 units in its death (frame 94). Accepted on 2026-11-20; the exporter prints the difference.
monster enforcer enforcer   stand,walk,run      2.5   --allow-linear-skinning
# 39 of the fiend's vertices have more than four influences and lose up to 9.5% of their weight.
monster demon    fiend      stand,walk,run      1.5
# The shambler's Rigify deform bones are Bendy Bones: each becomes one joint per segment endpoint (613 joints in all). A vertex on two of
# them has up to eight influences and keeps four.
monster shambler shambler   stand,walk,run      2.0
# LibreQuake's vore source is not what its MDL (2024) was made from: it sits 5.5 units lower (the MDL's feet stand on the bottom of the
# game's hull, -24), lacks a small part (10 vertices, 12 triangles) and its attack (frames 0 to 10) is another take, its arm up to 6.6
# units from the MDL's. Raised, and only its own vertices are checked; pain, death and walk are within 2.4 units.
monster shalrath vore       walk                7.0   --translate 0,0,5.5 -- --ignore-mdl-extras
# Chthon's MDL is 3.5 units from its own source (Blender against the MDL), which the IQM follows.
monster boss     chthon     walk                2.5   --first-frame 1 --last-frame 106

# Not here: the spawn (tarbaby). Its scream, tentacles and swell before it bursts are shape keys that move it non-rigidly, which IQM
# cannot store; it stays the MDL.
