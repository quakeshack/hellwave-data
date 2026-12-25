#!/usr/bin/env python3
"""Makes the sprites of a damaged turret: a puff of smoke and a small flame.

* smoke.png (APNG): one puff that grows, frays and thins out, played once. Light gray and
  shaded by the map: walls are darker than that in every light, and a darker gray was lost in front of them. Drawn by noise, nothing in it comes from another file.
* fire.gif: ../fire-small.gif, cut to the flame and made smaller. That one is as tall as a turret, and 500 pixels wide.

The settings of both are in the .json files next to them.

Usage: make_effects.py (writes next to itself; needs numpy, scipy and Pillow)
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence
from scipy.ndimage import gaussian_filter

HERE = Path(__file__).resolve().parent

SMOKE_SIZE = 96
SMOKE_FRAMES = 16
SMOKE_FRAME_MS = 110

# the flame in fire-small.gif: left, top, right, bottom
FLAME_CROP = (150, 30, 350, 470)
FLAME_SIZE = (80, 176)


def noise(rng, size, blur):
    """Soft noise from 0 to 1."""
    field = gaussian_filter(rng.random((size, size)), blur)
    return (field - field.min()) / (field.max() - field.min())


def make_smoke():
    rng = np.random.default_rng(7)
    y, x = np.mgrid[0:SMOKE_SIZE, 0:SMOKE_SIZE]
    x = (x - (SMOKE_SIZE - 1) / 2) / (SMOKE_SIZE / 2)
    y = (y - (SMOKE_SIZE - 1) / 2) / (SMOKE_SIZE / 2)
    billows = 0.65 * noise(rng, SMOKE_SIZE, 9) + 0.35 * noise(rng, SMOKE_SIZE, 4)
    shade = noise(rng, SMOKE_SIZE, 5)
    frames = []

    for frame in range(SMOKE_FRAMES):
        age = frame / (SMOKE_FRAMES - 1)
        radius = 0.34 + 0.74 * age ** 0.6
        distance = np.hypot(x, y) / radius
        # the edge is eaten away by the noise, the more the older the puff is
        density = np.clip(1.0 - distance ** 2 - (0.45 + 0.55 * age) * (1.0 - billows), 0.0, 1.0)
        fade = min(1.0, (frame + 1) / 3) * (1.0 - age) ** 0.8
        alpha = np.clip(density * 3.0, 0.0, 1.0) * fade
        gray = 95 + 150 * shade
        image = np.dstack([gray, gray, gray * 1.02, alpha * 255]).clip(0, 255).astype(np.uint8)
        frames.append(Image.fromarray(image, 'RGBA'))

    frames[0].save(HERE / 'smoke.png', save_all=True, append_images=frames[1:], duration=SMOKE_FRAME_MS, loop=1, disposal=1, blend=0)


def make_fire():
    source = Image.open(HERE.parent / 'fire-small.gif')
    frames, durations = [], []

    for frame in ImageSequence.Iterator(source):
        durations.append(frame.info['duration'])
        frames.append(frame.convert('RGB').crop(FLAME_CROP).resize(FLAME_SIZE, Image.Resampling.LANCZOS))

    # one palette for all frames, or the flame flickers in color
    strip = Image.new('RGB', (FLAME_SIZE[0] * len(frames), FLAME_SIZE[1]))
    for index, frame in enumerate(frames):
        strip.paste(frame, (index * FLAME_SIZE[0], 0))
    palette = strip.quantize(128)
    frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    frames[0].save(HERE / 'fire.gif', save_all=True, append_images=frames[1:], duration=durations, loop=0, disposal=2)


if __name__ == '__main__':
    make_smoke()
    make_fire()
