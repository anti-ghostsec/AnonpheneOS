#!/usr/bin/env python3
"""Draws AnonpheneOS's logo, a Doberman, and makes everything shown from it.

    scripts/make-branding.py

The logo is drawn from the shapes below. This writes:
- branding/anonphene-logo.svg: the logo, for the README and anywhere else;
- vendor/anonphene/branding/bootanimation.zip: the starting screen (the logo fades in, then
  its eyes glow while the phone starts);
- vendor/anonphene/branding/setupwizard_icon.xml: the logo as an Android vector drawable, for
  the setup wizard's welcome and finish screens.

Needs ffmpeg built with librsvg (Debian's is) to draw the boot animation's frames. The files
are committed, so a build doesn't need ffmpeg; run this again only after changing the logo.
"""

import io
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_SVG = ROOT / "branding/anonphene-logo.svg"
OUT_ZIP = ROOT / "vendor/anonphene/branding/bootanimation.zip"
OUT_VECTOR = ROOT / "vendor/anonphene/branding/setupwizard_icon.xml"

DISC = "#1d2125"
LINE = "#15181b"
GLOW = "#2ef08c"

# (kind, points or circle, fill, outlined). Drawn in order; outlined shapes get the dark edge.
# A Doberman's head on a round slate disc, in the same build as Whisker's cat: black-and-tan
# coat, cropped upright ears, a short cute muzzle, a keyhole on the forehead and glowing eyes.
TAN_D, TAN_L = "#bc5a32", "#d26a3f"      # tan markings, shadow and light side
COAT_D, COAT_L = "#3c444c", "#4a535c"    # black coat, as dark slate
BODY = [
    # the round backing, like the cat's
    ("circle", (256, 300, 162), "#56616c", True),
    ("halfdisc", (256, 300, 162), "#4b5560", False),
    # cropped ears: slate outside, tan inside
    ("polygon", "146,236 118,52 222,150", COAT_D, True),
    ("polygon", "156,196 130,92 198,152", TAN_D, True),
    ("polygon", "366,236 394,52 290,150", COAT_L, True),
    ("polygon", "356,196 382,92 314,152", TAN_L, True),
    # skull and cheeks: darker left half, lighter right half
    ("polygon", "256,118 192,122 142,178 130,250 166,314 214,338 256,338", COAT_D, True),
    ("polygon", "256,118 320,122 370,178 382,250 346,314 298,338 256,338", COAT_L, True),
    # tan cheeks
    ("polygon", "136,256 204,286 212,336 166,314", TAN_D, True),
    ("polygon", "376,256 308,286 300,336 346,314", TAN_L, True),
    # tan brow spots
    ("polygon", "186,170 222,164 220,186 192,190", TAN_D, True),
    ("polygon", "326,170 290,164 292,186 320,190", TAN_L, True),
    # short, round muzzle like the cat's: tan sides, a little dark bridge
    ("polygon", "256,244 214,250 194,294 214,334 256,344", TAN_D, True),
    ("polygon", "256,244 298,250 318,294 298,334 256,344", TAN_L, True),
    ("polygon", "242,232 270,232 274,272 238,272", COAT_L, True),
    # chin
    ("polygon", "236,344 276,344 268,364 244,364", TAN_D, True),
    # keyhole
    ("circle", (256, 150, 15), "#1d2125", False),
    ("polygon", "248,158 264,158 271,204 241,204", "#1d2125", False),
    # nose and mouth
    ("polygon", "234,274 278,274 270,294 256,302 242,294", LINE, False),
    ("polyline", "256,302 256,316", None, True),
    ("polyline", "238,314 247,324 256,316 265,324 274,314", None, True),
]
BACKING, HEAD = BODY[:2], BODY[2:]
# The parts that glow: the eyes.
GLOWING = [
    ("polygon", "172,212 228,220 216,242 186,238", GLOW, False),
    ("polygon", "340,212 284,220 296,242 326,238", GLOW, False),
]
TAG_KEYHOLE = []


# The head (all but the round backing) is drawn larger and centred, like the cat's head:
# scaled by HEAD_SCALE about HEAD_PIVOT, then moved so the pivot lands on HEAD_CENTRE.
HEAD_SCALE = 1.14
HEAD_PIVOT = (256, 208)
HEAD_CENTRE = (256, 250)
HEAD_SVG = (f"translate({HEAD_CENTRE[0]},{HEAD_CENTRE[1]}) scale({HEAD_SCALE}) "
            f"translate({-HEAD_PIVOT[0]},{-HEAD_PIVOT[1]})")


def svg_shape(kind, pts, fill, outlined, sw=7):
    edge = f' stroke="{LINE}" stroke-width="{sw:g}" stroke-linejoin="round" stroke-linecap="round"' if outlined else ""
    if kind == "circle":
        x, y, r = pts
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"{edge}/>'
    if kind == "halfdisc":
        x, y, r = pts
        return (f'<path d="M{x},{y - r} A{r},{r} 0 0,1 {x},{y + r} Z" fill="{fill}"/>'
                f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{LINE}" stroke-width="7"/>')
    if kind == "collar":
        return (f'<polyline points="{pts}" fill="none" stroke="{GLOW}" stroke-width="9" '
                'stroke-linecap="round" stroke-linejoin="round"/>')
    return f'<{kind} points="{pts}" fill="{fill or "none"}"{edge}/>'


def svg(disc=True, opacity=1.0, glow=5.0, glow_alpha=1.0):
    """The logo as SVG. Without the disc it's drawn on black, for the boot animation."""
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">',
           '<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
           f'<feGaussianBlur stdDeviation="{glow:.2f}" result="b"/>'
           '<feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
           '</filter></defs>']
    if not disc:
        out.append('<rect width="512" height="512" fill="#000000"/>')
    out.append(f'<g opacity="{opacity:.3f}">')
    if disc:
        out.append(f'<circle cx="256" cy="256" r="252" fill="{DISC}"/>')
    sw = 7 / HEAD_SCALE    # edges as thick as the backing's
    out += [svg_shape(*s) for s in BACKING]
    out.append(f'<g transform="{HEAD_SVG}">')
    out += [svg_shape(*s, sw=sw) for s in HEAD]
    out.append(f'<g filter="url(#glow)" opacity="{glow_alpha:.3f}">')
    out += [svg_shape(*s, sw=sw) for s in GLOWING]
    out.append("</g>")
    out += [svg_shape(*s, sw=sw) for s in TAG_KEYHOLE]
    out.append("</g></g></svg>")
    return "\n".join(out) + "\n"


def vector_path(kind, pts):
    if kind == "halfdisc":
        x, y, r = pts
        return f"M{x},{y - r} A{r},{r} 0 0,1 {x},{y + r} Z"
    if kind == "circle":
        x, y, r = pts
        return f"M{x - r},{y} a{r},{r} 0 1,0 {2 * r},0 a{r},{r} 0 1,0 {-2 * r},0 Z"
    p = pts.split()
    d = "M" + p[0] + "".join(" L" + q for q in p[1:])
    return d + (" Z" if kind == "polygon" else "")


def vector():
    """The logo as an Android vector drawable (no glow: vectors can't blur)."""
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- AnonpheneOS's logo. Made by scripts/make-branding.py; edit that, not this. -->",
           '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
           '    android:width="200dp"', '    android:height="200dp"',
           '    android:viewportWidth="512"', '    android:viewportHeight="512">',
           f'    <path android:fillColor="{DISC}" android:pathData="{vector_path("circle", (256, 256, 252))}"/>']
    head = False
    for kind, pts, fill, outlined in BACKING + HEAD + GLOWING + TAG_KEYHOLE:
        if not head and (kind, pts, fill, outlined) in HEAD:
            head = True
            out.append(f'    <group android:pivotX="{HEAD_PIVOT[0]}" android:pivotY="{HEAD_PIVOT[1]}"'
                       f' android:scaleX="{HEAD_SCALE}" android:scaleY="{HEAD_SCALE}"'
                       f' android:translateY="{HEAD_CENTRE[1] - HEAD_PIVOT[1]}">')
        sw = f"{7 / HEAD_SCALE:.2f}" if head else "7"
        attrs = [f'android:pathData="{vector_path("polyline" if kind == "collar" else kind, pts)}"']
        if fill:
            attrs.append(f'android:fillColor="{fill}"')
        if outlined:
            attrs += [f'android:strokeColor="{LINE}"', f'android:strokeWidth="{sw}"',
                      'android:strokeLineJoin="round"', 'android:strokeLineCap="round"']
        if kind == "collar":
            attrs += [f'android:strokeColor="{GLOW}"', 'android:strokeWidth="9"',
                      'android:strokeLineJoin="round"', 'android:strokeLineCap="round"']
        out.append("    <path " + "\n        ".join(attrs) + "/>")
    out.append("    </group>")
    out.append("</vector>")
    return "\n".join(out) + "\n"


SIZE = 480      # frame size; the boot animation centres it on the black screen
FPS = 30
FADE = 24       # frames of fading in, played once
PULSE = 60      # frames of one glow pulse, looped until the phone has started


def render(text, work, name):
    src = work / f"{name}.svg"
    dst = work / f"{name}.png"
    src.write_text(text)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"scale={SIZE}:{SIZE}",
                    "-frames:v", "1", str(dst)], check=True)
    return dst.read_bytes()


def bootanimation():
    import math
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        frames = []
        for i in range(FADE):
            t = (i + 1) / FADE
            frames.append((f"part0/{i:05d}.png",
                           render(svg(False, opacity=t * t * (3 - 2 * t), glow=2 + 3 * t, glow_alpha=t), work, f"a{i}")))
        for i in range(PULSE):
            w = 0.5 - 0.5 * math.cos(2 * math.pi * i / PULSE)   # 0 → 1 → 0
            frames.append((f"part1/{i:05d}.png",
                           render(svg(False, glow=5 + 4 * w, glow_alpha=0.75 + 0.25 * (1 - w)), work, f"b{i}")))
    desc = f"{SIZE} {SIZE} {FPS}\np 1 0 part0 #000000\np 0 0 part1 #000000\n"
    buf = io.BytesIO()
    # The boot animation reads files in place: they must be stored, not compressed.
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name, data in [("desc.txt", desc.encode())] + frames:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return buf.getvalue()


def main():
    OUT_SVG.parent.mkdir(parents=True, exist_ok=True)
    OUT_ZIP.parent.mkdir(parents=True, exist_ok=True)
    OUT_SVG.write_text(svg())
    OUT_VECTOR.write_text(vector())
    OUT_ZIP.write_bytes(bootanimation())
    for p in (OUT_SVG, OUT_VECTOR, OUT_ZIP):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size // 1024} KiB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
