"""BUSTA BEAT app icons: a 3x3 block of rubber drum pads on the walnut desk, a few lit in the app's LED colours.
Writes icon-192.png, icon-512.png (rounded, for launchers that show the icon as is), icon-maskable-512.png
(full bleed, the pads inside the safe circle) and favicon-32.png."""
import sys
from PIL import Image, ImageDraw, ImageFilter

out = sys.argv[1]
SS = 4  # draw big, then shrink for smooth edges

LIT = {0: (255, 75, 43), 4: (255, 181, 52), 5: (126, 224, 106), 7: (111, 240, 214)}


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw(size, full_bleed, grid_frac):
    S = size * SS
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    bg = Image.new('RGBA', (S, S))
    px = bg.load()
    top, bot = (0x3A, 0x2A, 0x20), (0x14, 0x0F, 0x0C)
    for y in range(S):
        c = lerp(top, bot, y / (S - 1))
        for x in range(S):
            px[x, y] = c + (255,)
    # faint wood grain
    grain = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(grain)
    for i in range(-S // 30, S, max(1, S // 36)):
        g.line([(0, i), (S, i + S // 30)], fill=(0, 0, 0, 55), width=max(1, S // 260))
    bg.alpha_composite(grain)
    mask = Image.new('L', (S, S), 0)
    md = ImageDraw.Draw(mask)
    if full_bleed:
        md.rectangle([0, 0, S, S], fill=255)
    else:
        md.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=255)
    img.paste(bg, (0, 0), mask)

    # pad housing
    gw = S * grid_frac
    x0 = (S - gw) / 2
    gap = gw * 0.06
    pad = (gw - 2 * gap) / 3
    d = ImageDraw.Draw(img)
    hous = gw * 0.07
    d.rounded_rectangle([x0 - hous, x0 - hous, x0 + gw + hous, x0 + gw + hous], radius=int(gw * 0.12), fill=(0x22, 0x23, 0x27, 255), outline=(0, 0, 0, 255), width=max(1, S // 128))
    glow = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for k in range(9):
        r, c = divmod(k, 3)
        px0, py0 = x0 + c * (pad + gap), x0 + r * (pad + gap)
        box = [px0, py0, px0 + pad, py0 + pad]
        rad = int(pad * 0.18)
        if k in LIT:
            col = LIT[k]
            gd.rounded_rectangle([box[0] - pad * .1, box[1] - pad * .1, box[2] + pad * .1, box[3] + pad * .1], radius=rad, fill=col + (150,))
    glow = glow.filter(ImageFilter.GaussianBlur(S / 40))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    for k in range(9):
        r, c = divmod(k, 3)
        px0, py0 = x0 + c * (pad + gap), x0 + r * (pad + gap)
        box = [px0, py0, px0 + pad, py0 + pad]
        rad = int(pad * 0.18)
        # shadow plane
        d.rounded_rectangle([box[0], box[1] + pad * .06, box[2], box[3] + pad * .06], radius=rad, fill=(0, 0, 0, 200))
        if k in LIT:
            col = LIT[k]
            hi = lerp(col, (255, 255, 255), .45)
        else:
            col, hi = (0x3B, 0x3D, 0x43), (0x5A, 0x5D, 0x64)
        d.rounded_rectangle(box, radius=rad, fill=col + (255,))
        # light edge along the top
        d.rounded_rectangle([box[0] + pad * .08, box[1] + pad * .07, box[2] - pad * .08, box[1] + pad * .2], radius=int(pad * .06), fill=hi + (170,))
    return img.resize((size, size), Image.LANCZOS)


draw(512, False, 0.62).save(f'{out}/icon-512.png')
draw(192, False, 0.62).save(f'{out}/icon-192.png')
draw(512, True, 0.50).save(f'{out}/icon-maskable-512.png')
draw(32, False, 0.74).save(f'{out}/favicon-32.png')
print('icons written')
