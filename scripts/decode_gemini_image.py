#!/usr/bin/env python3
"""Decode a canvas data-URL into a real image file.

When you extract a Gemini image via canvas.toDataURL(), the base64 string is
far larger than the tool-output limit, so the harness spills it to a file and
hands you the path. That file is what this script reads.

The spill format is normally a JSON array of {"type","text"} objects where the
text is itself a JSON-encoded string containing the data URL, but a bare data
URL also turns up, so both are handled.

Usage:
    python decode_gemini_image.py <saved-tool-result.txt> <out.jpg>
    python decode_gemini_image.py <saved.txt> <out.jpg> --quiet
"""
import argparse
import base64
import json
import sys
from pathlib import Path


def extract_data_url(raw: str) -> str:
    """Pull the data URL out of whatever wrapper it arrived in."""
    text = raw.strip()

    # Wrapper 1: JSON array of content blocks -> take the first text block.
    if text.startswith("["):
        try:
            blocks = json.loads(text)
            if isinstance(blocks, list) and blocks:
                first = blocks[0]
                text = first.get("text", "") if isinstance(first, dict) else str(first)
        except json.JSONDecodeError:
            # Truncated or trailing junk. raw_decode grabs the first valid value.
            try:
                value, _ = json.JSONDecoder().raw_decode(text)
                if isinstance(value, list) and value and isinstance(value[0], dict):
                    text = value[0].get("text", "")
            except ValueError:
                pass

    text = text.strip()

    # Wrapper 2: the payload is a JSON-quoted string ("data:image/...").
    if text.startswith('"'):
        try:
            text, _ = json.JSONDecoder().raw_decode(text)
        except ValueError:
            text = text.strip('"')

    if "base64," not in text:
        raise ValueError(
            "No base64 payload found. The extraction probably failed rather than "
            "spilled -- a CORS-tainted canvas raises before returning any data. "
            "Re-check whether the image was a googleusercontent CDN URL, and if so "
            "regenerate that scene to get a blob: URL."
        )
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="Saved tool-result file containing the data URL")
    ap.add_argument("dst", help="Image path to write (.jpg / .png)")
    ap.add_argument("--quiet", action="store_true", help="Suppress the success line")
    args = ap.parse_args()

    src = Path(args.src)
    if not src.is_file():
        print(f"error: no such file: {src}", file=sys.stderr)
        return 1

    raw = src.read_text(encoding="utf-8", errors="ignore")

    try:
        data_url = extract_data_url(raw)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    payload = data_url.split("base64,", 1)[1]
    # Tolerate whitespace/newlines and any missing '=' padding.
    payload = "".join(payload.split())
    payload += "=" * (-len(payload) % 4)

    try:
        blob = base64.b64decode(payload)
    except Exception as exc:  # noqa: BLE001 - surface any codec failure plainly
        print(f"error: base64 decode failed: {exc}", file=sys.stderr)
        return 1

    dst = Path(args.dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(blob)

    if not args.quiet:
        print(f"wrote {dst}  ({len(blob):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
