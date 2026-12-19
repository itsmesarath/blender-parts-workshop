"""Generate original Kestrel 09 paint masks and a runnable Workshop recipe."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np


TARGET = Path(sys.argv[sys.argv.index('--')+1]).resolve()
TARGET.mkdir(exist_ok=False, parents=True)
SOURCE = Path(__file__).with_suffix('.json')
SETTINGS = json.loads(SOURCE.read_text(encoding='utf8'))
INK, JADE, CREAM, BRASS = [np.array(list(bytes.fromhex(c[1:])), dtype='f')/255.
                            for c in SETTINGS['palette'].values()]
RNG = np.random.default_rng(59)


def save(name, pixels, color=False):
    height, width = pixels.shape[:2]
    texture = bpy.data.images.new(name, width, height, alpha=False)
    texture.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    rgba = np.ones((height, width, 4), dtype='f')
    rgba[:, :, :3] = np.clip(pixels, 0, 1)
    texture.pixels.foreach_set(rgba.ravel())
    texture.update()
    texture.file_format = 'PNG'
    texture.filepath_raw = str(TARGET / (name+'.png'))
    texture.save()
    bpy.data.images.remove(texture)


def digits(x, y):
    """Two forward-leaning, rounded racing digits on a one-unit cap height."""
    x = x - .21*y

    def oval(cx, cy, rx, ry):
        return ((x-cx)/rx)**4 + ((y-cy)/ry)**4 < 1

    zero = oval(-.407, 0, .365, .50) & ~oval(-.407, 0, .144, .332)
    nine = oval(.406, .175, .365, .325) & ~oval(.406, .175, .143, .160)
    tail = oval(.406, -.235, .365, .265) & (x > .549) & (y < .181)
    foot = oval(.406, -.229, .365, .271) & (y < -.306)
    return zero | nine | tail | foot


def lettering(x, y):
    """Draw the seven glyphs as strokes at a fixed physical size in both UV islands."""
    glyphs = [
        [[(0,0),(0,1)],[(.68,1),(0,.44)],[(.24,.64),(.68,0)]],
        [[(.68,0),(0,0),(0,1),(.68,1)],[(0,.50),(.52,.50)]],
        [[(.65,.94),(.54,1),(.11,1),(0,.89),(0,.65),(.12,.54),
          (.56,.46),(.68,.35),(.68,.11),(.56,0),(.1,0),(0,.08)]],
        [[(-.04,1),(.72,1)],[(.34,1),(.34,0)]],
        [[(0,0),(0,1),(.52,1),(.68,.86),(.68,.63),(.52,.5),(0,.50)],
         [(.29,.50),(.70,0)]],
        [],
        [[(0,1),(0,0),(.65,0)]]]
    glyphs[5] = glyphs[1]
    x = x.reshape(1, -1)
    result = np.zeros((len(y), x.shape[1]), dtype=bool)
    sel = np.where(abs(y[:, 0]) < .026)[0]
    cols = np.where(abs(x[0]) < .239)[0]
    xx = (x[:, cols] - .21*y[sel])/.039 + .34
    yy = y[sel]/.039 + .5
    mask = np.zeros_like(xx, dtype=bool)
    for i, glyph in enumerate(glyphs):
        for stroke in glyph:
            for (a, b), (u, v) in zip(stroke, stroke[1:]):
                dx, dy = u-a, v-b
                rx, ry = xx - (i-3)*1.48 - a, yy - b
                t = np.clip((rx*dx + ry*dy)/(dx*dx + dy*dy), 0, 1)
                mask |= (rx - t*dx)**2 + (ry - t*dy)**2 <= .073**2
    result[np.ix_(sel, cols)] = mask
    return result


def crest(paint, x, y):
    """A two-tone wing insignia remains legible at either end of the car."""
    ix = np.where(abs(x) < .245)[0]
    iy = np.where(abs(y[:, 0]) < .245)[0]
    v, u = x[ix]/.235, abs(y[iy])/.235

    def shape(points, ink):
        interior = np.zeros((len(iy), len(ix)), dtype=bool)
        for (a, b), (c, d) in zip(points, points[1:]+points[:1]):
            if b != d:
                interior ^= ((v > b) != (v > d)) & (u < a + (v-b)*(c-a)/(d-b))
        temp = paint[np.ix_(iy, ix)]
        temp[interior] = ink
        paint[np.ix_(iy, ix)] = temp

    shape([(0,.51),(.145,.26),(.08,-.34),(0,-.64)], BRASS)
    shape([(.21,.22),(.94,.31),(.73,.055),(.16,-.095)], CREAM)
    shape([(.16,-.19),(.615,-.03),(.394,-.31),(.095,-.51)], BRASS)


def artwork(side, reverse=False):
    width, height = 4096, 1024 if side else 2048
    u = ((np.arange(width, dtype='f')+.5)/width-.5)*(5 if side else 6.25)
    v = (np.arange(height, dtype='f')[:, None]+.5)/height
    paint = np.full((height, width, 3), JADE, dtype='f')
    if side:
        z = v * 1.125
        # The lower sill stops picking up bright detail below the door.
        sweep = .28 + .51 / (1. + np.exp(-3.85*(u-.835)))
        margin = z-sweep
        paint[margin < 0] = INK
        paint[(margin > .013) & (margin < .022)] = BRASS
        # One tapered slipstream over the rear shoulder, tucked into the intake.
        width = .15*np.clip((u-.015)*1.61, 0, 1)*np.clip((2.3-u)*1.32, 0, 1)
        paint[(margin > .04) & (margin < .04+width)] = CREAM
        paint[(margin > .055+width) & (margin < .067+width) & (u > .3) & (u < 2.19)] = BRASS
        x = (u+.23)*(-1 if reverse else 1)
        paint[digits(x/.301, (z-.577)/.301)] = CREAM
        paint[lettering(x, z-.372)] = BRASS
        # Three small team marks on the front fender.
        for offset in (-.011, .026, .063):
            paint[(abs(u+1.972-.27*(z-.623)-offset) < .009) & (z > .575) & (z < .691)] = BRASS
    else:
        y = (v-.5)*2.5
        a = abs(y[:, 0])
        paint[a < .156] = CREAM
        paint[a < .017] = JADE
        paint[(a > .176) & (a < .193)] = BRASS
        # The bonnet crest reads from the front and from overhead.
        x = -(u+1.705)
        disk = x*x + y*y
        for radius, color in ((.301, JADE), (.284, BRASS), (.277, JADE),
                              (.260, CREAM), (.251, INK)):
            paint[disk < radius**2] = color
        crest(paint, x, y)
    return paint


def finish(stem, paint):
    save(stem, paint, True)
    # Large, quiet panels. Slightly more satin cream vinyl shares an understated coat.
    sample = paint[::2, ::2]
    vinyl = sample[:, :, 0] > .75
    rough = np.where(vinyl, .335, .273) + RNG.normal(0, .010, vinyl.shape)
    save(stem+'-rough', rough[:, :, None])


finish('flank', np.vstack((artwork(True), artwork(True, True))))
finish('deck', artwork(False))
(TARGET / 'finish.json').write_text(json.dumps(SETTINGS['surfaces'], indent=2)+'\n', encoding='utf8')
