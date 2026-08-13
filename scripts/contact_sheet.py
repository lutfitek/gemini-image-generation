#!/usr/bin/env python3
"""Build a labelled contact sheet so drift is visible at a glance.

Individual panels almost always look fine on their own. Character and style
drift only shows up in comparison, so the point of this script is to make that
comparison one cheap step instead of a dozen separate image reads.

Usage:
    python contact_sheet.py <images-dir> -o sheet.jpg
    python contact_sheet.py a.jpg b.jpg c.jpg -o sheet.jpg
    python contact_sheet.py <dir> -o sheet.jpg --cols 2 --width 640
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("error: Pillow is required -> pip install pillow", file=sys.stderr)
    raise SystemExit(1)

EXTS = {".jpg", ".jpeg", ".png", ".webp"}
LABEL_H = 34
BAR = (20, 20, 20)
BAR_TEXT = (255, 255, 255)
BG = (255, 255, 255)


def natural_key(p: Path):
    """Sort so page2 lands before page10, and cover leads."""
    import re
    stem = p.stem.lower()
    lead = 0 if stem.startswith("cover") else 1
    parts = [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", stem)]
    return (lead, parts)


def load_font(size: int):
    for name in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def collect(inputs) -> list[Path]:
    paths: list[Path] = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            paths += [c for c in p.iterdir()
                      if c.suffix.lower() in EXTS and not c.name.startswith("_")]
        elif p.is_file():
            paths.append(p)
        else:
            print(f"warning: skipping missing path {p}", file=sys.stderr)
    return sorted(set(paths), key=natural_key)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", help="Image files, or a directory of them")
    ap.add_argument("-o", "--out", default="_contact_sheet.jpg", help="Output path")
    ap.add_argument("--width", type=int, default=520, help="Cell width in px (default 520)")
    ap.add_argument("--cols", type=int, default=1,
                    help="Columns (default 1 -- a single column keeps wide spreads readable)")
    args = ap.parse_args()

    paths = collect(args.inputs)
    if not paths:
        print("error: no images found", file=sys.stderr)
        return 1

    cell_w = args.width
    font = load_font(max(14, cell_w // 20))

    cells = []
    for p in paths:
        try:
            im = Image.open(p).convert("RGB")
        except Exception as exc:  # noqa: BLE001
            print(f"warning: could not open {p}: {exc}", file=sys.stderr)
            continue
        h = max(1, round(im.height * cell_w / im.width))
        cells.append((p.name, im.resize((cell_w, h))))

    if not cells:
        print("error: no readable images", file=sys.stderr)
        return 1

    cols = max(1, args.cols)
    rows = [cells[i:i + cols] for i in range(0, len(cells), cols)]
    row_heights = [max(im.height for _, im in row) + LABEL_H for row in rows]

    sheet = Image.new("RGB", (cell_w * cols, sum(row_heights)), BG)
    draw = ImageDraw.Draw(sheet)

    y = 0
    for row, row_h in zip(rows, row_heights):
        for col, (name, im) in enumerate(row):
            x = col * cell_w
            draw.rectangle([x, y, x + cell_w, y + LABEL_H], fill=BAR)
            draw.text((x + 8, y + LABEL_H // 2), name, font=font, fill=BAR_TEXT, anchor="lm")
            sheet.paste(im, (x, y + LABEL_H))
        y += row_h

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    print(f"wrote {out}  ({sheet.width}x{sheet.height}, {len(cells)} images)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
