#!/usr/bin/env python3
"""Render a book cover image (title / subtitle / centered emoji / author / publisher) via Playwright."""

import argparse
import sys
from pathlib import Path
from urllib.parse import quote

DEFAULT_PUBLISHER = "สำนักพิมพ์ก๊อปวาง"
DEFAULT_EMOJI = "📖"
DEFAULT_THEME = "ink"
# A4 portrait (210 × 297 mm) at 300 DPI — print-ready, ratio 1:√2
DEFAULT_SIZE = (2480, 3508)
THEMES = ("ink", "paper", "ocean", "forest", "royal", "sunset")
TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "cover.html"


def parse_size(value: str) -> tuple[int, int]:
    try:
        w, h = value.lower().split("x")
        return int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError(f"size must look like 1600x2560, got {value!r}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a book cover image with Playwright.")
    parser.add_argument("--title", required=True, help="Book title (top, above the emoji)")
    parser.add_argument("--kicker", default="",
                        help="Optional lead-in line above the title (series name, "
                             "setup phrase — optional)")
    parser.add_argument("--subtitle", default="", help="Subtitle under the title (optional)")
    parser.add_argument("--author", default="", help="Author name (bottom-left, optional)")
    parser.add_argument("--publisher", default=DEFAULT_PUBLISHER,
                        help=f"Publisher line (default: {DEFAULT_PUBLISHER})")
    parser.add_argument("--emoji", default=DEFAULT_EMOJI,
                        help="One emoji that represents the title, rendered in the "
                             "open band below the text block (default: 📖)")
    parser.add_argument("--theme", default=DEFAULT_THEME, choices=THEMES,
                        help=f"Color theme (default: {DEFAULT_THEME}; one of {', '.join(THEMES)})")
    parser.add_argument("--accent", default="",
                        help="Accent color as 6-digit hex without '#', e.g. FBBF24")
    parser.add_argument("--out", default="cover.png", help="Output PNG path (default: cover.png)")
    parser.add_argument("--size", type=parse_size, default=DEFAULT_SIZE,
                        help="Image size as WIDTHxHEIGHT (default: 2480x3508 = "
                             "A4 portrait at 300 DPI; other A4 sizes: 1240x1754 "
                             "@150 DPI, 1748x2480 @200 DPI)")
    parser.add_argument("--scale", type=float, default=1.0,
                        help="Device scale factor, 2 doubles the pixel size (default: 1.0)")
    parser.add_argument("--frame", action="store_true",
                        help="Draw the hairline trim frame (off by default)")
    parser.add_argument("--debug", action="store_true",
                        help="QA: draw a magenta line at the emoji's target band "
                             "midpoint and print it")
    args = parser.parse_args()

    if not TEMPLATE.is_file():
        print(f"error: template not found: {TEMPLATE}", file=sys.stderr)
        return 1

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("error: playwright is not installed.\n"
              "  pip install playwright && playwright install chromium", file=sys.stderr)
        return 1

    width, height = args.size
    query = "&".join([
        "title=" + quote(args.title),
        "kicker=" + quote(args.kicker),
        "subtitle=" + quote(args.subtitle),
        "author=" + quote(args.author),
        "publisher=" + quote(args.publisher),
        "emoji=" + quote(args.emoji),
        "theme=" + quote(args.theme),
        "accent=" + quote(args.accent),
        "frame=" + ("1" if args.frame else ""),
        "debug=" + ("1" if args.debug else ""),
    ])
    url = TEMPLATE.as_uri() + "?" + query

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height},
                                device_scale_factor=args.scale)
        page.goto(url)
        page.wait_for_load_state("networkidle")
        band_mid = page.evaluate("window.__emojiY || window.__bandMid || 0")
        out = Path(args.out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out))
        browser.close()

    print(f"created: {out} ({width}x{height} @ {args.scale}x, theme={args.theme})")
    if args.debug:
        print(f"debug: emoji centre at y={band_mid:.0f} "
              f"({100 * band_mid / height:.1f}% of height; reference = 64.7%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
