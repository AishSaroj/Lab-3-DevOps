"""Render captured terminal output (a text file) into a terminal-style PNG for the report.

usage: python render_terminal.py <in.txt> <out.png> [--title T] [--start N] [--end M] [--grep REGEX --context K]
"""
import argparse
import re
import textwrap

from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("dst")
ap.add_argument("--title", default="Terminal")
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--grep")
ap.add_argument("--context", type=int, default=0)
ap.add_argument("--max-lines", type=int, default=70)
ap.add_argument("--width", type=int, default=150)
a = ap.parse_args()

with open(a.src, encoding="utf-8-sig", errors="replace") as fh:
    lines = [ln.rstrip("\n").replace("\t", "    ") for ln in fh]
lines = [re.sub(r"\x1b\[[0-9;]*m", "", ln) for ln in lines]
lines = lines[a.start - 1:(a.end or len(lines))]
if a.grep:
    keep = set()
    for i, ln in enumerate(lines):
        if re.search(a.grep, ln):
            keep.update(range(max(0, i - a.context), min(len(lines), i + a.context + 1)))
    lines = [lines[i] for i in sorted(keep)]
wrapped = []
for ln in lines:
    wrapped.extend(textwrap.wrap(ln, a.width, replace_whitespace=False, drop_whitespace=False) or [""])
if len(wrapped) > a.max_lines:
    wrapped = wrapped[: a.max_lines - 1] + [f"... ({len(wrapped) - a.max_lines + 1} more lines in evidence file)"]

font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 15)
bold = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 15)
cw, lh = font.getbbox("M")[2], 20
W = max(700, cw * min(a.width, max((len(l) for l in wrapped), default=40)) + 40)
H = 44 + lh * len(wrapped) + 20
img = Image.new("RGB", (W, H), (30, 30, 30))
d = ImageDraw.Draw(img)
d.rectangle([0, 0, W, 30], fill=(60, 60, 60))
for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
    d.ellipse([12 + i * 22, 9, 24 + i * 22, 21], fill=c)
d.text((90, 7), a.title, fill=(220, 220, 220), font=bold)

y = 40
for ln in wrapped:
    color = (204, 204, 204)
    s = ln.strip()
    if s.startswith("$ ") or s.startswith("PS "):
        color = (97, 214, 214)
    elif re.search(r"fatal|FAILED|ERROR|Error:|CRITICAL|failed=[1-9]", ln):
        color = (241, 76, 76)
    elif re.search(r"changed:|changed=[1-9]|WARNING|HIGH|MEDIUM|Pending|~ ", ln):
        color = (229, 192, 123)
    elif re.search(r"ok:|SUCCESS|passed|PASSED|ok=|Apply complete|Success|UP|\+ ", ln):
        color = (125, 200, 110)
    elif s.startswith("#") or s.startswith("PLAY") or s.startswith("TASK"):
        color = (130, 170, 255)
    d.text((20, y), ln, fill=color, font=font)
    y += lh
img.save(a.dst)
print(f"{a.dst}: {len(wrapped)} lines, {W}x{H}")
