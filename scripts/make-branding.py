#!/usr/bin/env python3
"""Draws AnonpheneOS's logo and makes everything shown from it.

    scripts/make-branding.py

The logo is a dog drawn from the shapes below. This writes:
- branding/anonphene-logo.svg: the logo, for the README and anywhere else;
- vendor/anonphene/branding/bootanimation.zip: the starting screen (the logo fades in, then
  its eyes and collar glow while the phone starts);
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
BODY = [
    # chest
    ("polygon", "146,300 366,300 388,412 256,474 124,412", "#56616c", True),
    ("polygon", "256,300 366,300 388,412 256,474", "#65717c", True),
    # floppy ears
    ("polygon", "196,96 118,112 84,206 104,300 150,252 158,140", "#5d6873", True),
    ("polygon", "118,112 84,206 104,300 128,196", "#4a545e", True),
    ("polygon", "316,96 394,112 428,206 408,300 362,252 354,140", "#6a7681", True),
    ("polygon", "394,112 428,206 408,300 384,196", "#56616c", True),
    # head: darker left half, lighter right half
    ("polygon", "256,96 196,96 158,140 148,222 184,286 256,286", "#bc5a32", True),
    ("polygon", "256,96 316,96 354,140 364,222 328,286 256,286", "#d26a3f", True),
    # brow
    ("polyline", "158,140 210,176 256,168 302,176 354,140", None, True),
    # muzzle
    ("polygon", "256,232 206,232 184,300 212,354 256,354", "#7b8792", True),
    ("polygon", "256,232 306,232 328,300 300,354 256,354", "#8b97a2", True),
    # chin
    ("polygon", "216,354 296,354 280,386 232,386", "#c8623a", True),
    # keyhole
    ("circle", (256, 140, 15), DISC, False),
    ("polygon", "248,148 264,148 271,196 241,196", DISC, False),
    # nose and mouth
    ("polygon", "228,258 284,258 274,286 256,296 238,286", LINE, False),
    ("polyline", "256,296 256,318", None, True),
    ("polyline", "236,332 256,318 276,332", None, True),
]
# The parts that glow: eyes, collar and its tag.
GLOWING = [
    ("polygon", "184,192 234,204 222,226 194,222", GLOW, False),
    ("polygon", "328,192 278,204 290,226 318,222", GLOW, False),
    ("collar", "168,372 256,404 344,372", None, False),
    ("circle", (256, 420, 15), GLOW, False),
]
TAG_KEYHOLE = [
    ("circle", (256, 416, 4.5), DISC, False),
    ("polygon", "254,419 258,419 260,428 252,428", DISC, False),
]


def svg_shape(kind, pts, fill, outlined):
    edge = f' stroke="{LINE}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"' if outlined else ""
    if kind == "circle":
        x, y, r = pts
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"{edge}/>'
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
    out += [svg_shape(*s) for s in BODY]
    out.append(f'<g filter="url(#glow)" opacity="{glow_alpha:.3f}">')
    out += [svg_shape(*s) for s in GLOWING]
    out.append("</g>")
    out += [svg_shape(*s) for s in TAG_KEYHOLE]
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def vector_path(kind, pts):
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
    for kind, pts, fill, outlined in BODY + GLOWING + TAG_KEYHOLE:
        attrs = [f'android:pathData="{vector_path("polyline" if kind == "collar" else kind, pts)}"']
        if fill:
            attrs.append(f'android:fillColor="{fill}"')
        if outlined:
            attrs += [f'android:strokeColor="{LINE}"', 'android:strokeWidth="7"',
                      'android:strokeLineJoin="round"', 'android:strokeLineCap="round"']
        if kind == "collar":
            attrs += [f'android:strokeColor="{GLOW}"', 'android:strokeWidth="9"',
                      'android:strokeLineJoin="round"', 'android:strokeLineCap="round"']
        out.append("    <path " + "\n        ".join(attrs) + "/>")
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
