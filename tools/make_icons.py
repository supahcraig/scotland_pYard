"""Draw the home-screen icons: a mustard disc with a dark X on ink.
Run once from the repo root with the venv's Python; the PNGs are committed."""
import os
from PIL import Image, ImageDraw

INK, MUSTARD = (11, 13, 18), (227, 178, 60)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'images')


def icon(size):
    im = Image.new('RGB', (size, size), INK)
    d = ImageDraw.Draw(im)
    m = size * 0.14                                  # margin keeps the disc inside a maskable safe zone
    d.ellipse([m, m, size - m, size - m], fill=MUSTARD)
    w = max(3, int(size * 0.075))
    a, b = size * 0.36, size * 0.64
    d.line([a, a, b, b], fill=INK, width=w)
    d.line([b, a, a, b], fill=INK, width=w)
    return im


if __name__ == '__main__':
    for s in (192, 512):
        icon(s).save(os.path.join(OUT, f'icon-{s}.png'))
        print('wrote', f'icon-{s}.png')
