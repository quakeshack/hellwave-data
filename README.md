# Hellwave Game Data

## Maps

### Doom

The second map to experiment with WAD3 texture support as well as PBR materials. It’s designed after Classic Doom’s E1M7.

### E1M2

The first map to validate the game concept. It’s based on Quake’s E1M2, some improved lighting and slight changes to incorporate the new game mechanics as well as some creative doodling.

## Credits

- `quake.wad`, `base.wad`, `medieval.wad`, `metal.wad`, `start.wad`, and `wizard.wad` are stock Quake resources by id Software.
- `itsitaly.wad` taken from the original Counter-Strike mod.
- `doom.wad` contains textures extracted from Classic Doom.
- `apocrypha.wad` - https://www.quaddicted.com/webarchive/kell.quaddicted.com/q1textures.html
- `fury.wad` - https://www.quaddicted.com/webarchive/kell.quaddicted.com/q1textures.html
- `digits-devtex.wad` - https://gamebanana.com/mods/6693
- `kdmtex.wad` - https://www.quaddicted.com/webarchive/kell.quaddicted.com/q1textures.html
- `knave.wad` - https://www.quaddicted.com/webarchive/kell.quaddicted.com/q1textures.html
- `malta.wad` - https://github.com/SewerHrehorowicz/sh_quake/blob/main/wads/malta.wad
- `thantex.wad` - credits pending
- The models `progs/*.iqm` with their textures are made from [LibreQuake](https://github.com/lavenderdotpet/LibreQuake) (BSD 3-Clause) with `progs/src/build-models.sh`. The turret (`progs/turret_*.iqm`) is its Super Nailgun (`g_nail2`) on a tripod of our own,
  which is painted with pieces of the same skin (`progs/src/build-turret.py`).
- The smoke and the flames of a damaged turret (`gfx/turret/`) are made with `gfx/turret/make_effects.py`: the smoke from noise, the flames from `gfx/fire-small.gif`.
- The announcer of the kill streaks (`sound/streak/`) is from the [Multikill Voice SFX](https://cmesias.itch.io/multikill-sfx) by cmesias (CC0), converted to MP3.
