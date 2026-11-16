#!/usr/bin/env bash
# Rebuilds Hellwave's player and weapon models (IQM) from the LibreQuake sources into progs/.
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
