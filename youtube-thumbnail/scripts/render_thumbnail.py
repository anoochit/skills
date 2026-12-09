#!/usr/bin/env python3
"""Render a YouTube thumbnail image with Playwright.

Renders templates/thumbnail.html in headless Chromium and screenshots it to
PNG/JPG/WEBP. Supports text-only, split (text + photo) and full-bleed photo
layouts.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "templates" / "thumbnail.html"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HEX_RE = re.compile(r"^(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
LAYOUTS = ("text", "split", "photo")


def parse_size(value: str) -> tuple[int, int]:
    try:
        w, h = value.lower().split("x")
        w, h = int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError(f"size must look like 1280x720, got {value!r}")
    if w < 16 or h < 16:
        raise argparse.ArgumentTypeError(f"size too small: {value!r}")
    return w, h


def normalize_accent(value: str) -> str | None:
    v = (value or "").strip().lstrip("#")
    if not HEX_RE.match(v):
        return None
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return "#" + v


def human(path: Path) -> str:
    try:
        size = path.stat().st_size
    except OSError:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f" ({size:.0f} {unit})" if unit == "B" else f" ({size:.1f} {unit})"
        size /= 1024
    return ""


def build_url(title, subtitle, channel, badge, emoji, accent, theme, layout, image) -> str:
    params = {
        "title": title,
        "subtitle": subtitle,
        "channel": channel,
        "badge": badge,
        "emoji": emoji,
        "accent": accent,
        "theme": theme,
        "layout": layout,
        "image": image,
    }
    return TEMPLATE.as_uri() + "?" + urlencode(params)


# --------------------------------------------------- playwright plumbing ---

def _imports_playwright(interpreter: str) -> bool:
    try:
        r = subprocess.run([interpreter, "-c", "import playwright"],
                           capture_output=True, timeout=30, creationflags=NO_WINDOW)
    except Exception:
        return False
    return r.returncode == 0


def fallback_interpreter() -> str | None:
    """Find another Python on this machine that has Playwright installed.

    `python` on PATH is often a project virtualenv that does not have it,
    while the interpreter behind `pip` does - that is the usual fix.
    """
    candidates: list[str] = []
    pip = shutil.which("pip")
    if pip:
        sibling = Path(pip).with_name("python.exe" if os.name == "nt" else "python3")
        candidates += [str(sibling), str(Path(pip).with_name("python"))]
    for name in ("python3", "py"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates += sorted(str(p) for p in
                             Path(local, "Programs", "Python").glob("*/python.exe"))

    seen: set[str] = set()
    for cand in candidates:
        if cand in seen or not Path(cand).is_file():
            continue
        seen.add(cand)
        if Path(cand).resolve() == Path(sys.executable).resolve():
            continue
        if _imports_playwright(cand):
            return cand
    return None


def screenshot(page, out: Path, quality: int) -> None:
    ext = out.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        page.screenshot(path=str(out), type="jpeg", quality=quality)
    elif ext == ".webp":
        page.screenshot(path=str(out), type="webp", quality=quality)
    else:
        page.screenshot(path=str(out), type="png")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Create a YouTube thumbnail image with Playwright.")
    ap.add_argument("--title", required=True,
                    help="Title text. '|' forces a line break, **word** highlights in the accent colour.")
    ap.add_argument("--subtitle", default="", help="Small line under the title")
    ap.add_argument("--channel", default="", help="Channel name, bottom-left next to the play mark")
    ap.add_argument("--badge", default="", help="Badge pill, e.g. NEW or EP.07")
    ap.add_argument("--emoji", default="", help="Large emoji on the right, e.g. '🤯'")
    ap.add_argument("--image", default="",
                    help="Background/side photo (local file path) - required for split/photo layouts")
    ap.add_argument("--layout", choices=LAYOUTS, default=None,
                    help="text = graphic only, split = text left / photo right, "
                         "photo = full-bleed photo (default: photo when --image is given, else text)")
    ap.add_argument("--accent", default="#FF0033", help="Accent colour hex (default #FF0033)")
    ap.add_argument("--theme", choices=("dark", "light"), default="dark",
                    help="Colour scheme for graphic backgrounds (default dark)")
    ap.add_argument("--size", type=parse_size, default=(1280, 720),
                    help="WIDTHxHEIGHT (default 1280x720, YouTube's minimum thumbnail size)")
    ap.add_argument("--scale", type=float, default=1.0,
                    help="Device scale factor: 2 renders 2560x1440 from a 1280x720 layout (default 1)")
    ap.add_argument("--quality", type=int, default=92,
                    help="JPG/WEBP quality, 1-100 (default 92)")
    ap.add_argument("--out", default="thumb.png",
                    help="Output path (.png/.jpg/.jpeg/.webp, default thumb.png)")
    args = ap.parse_args()

    if not TEMPLATE.is_file():
        print(f"error: template not found: {TEMPLATE}", file=sys.stderr)
        return 1

    accent = normalize_accent(args.accent)
    if accent is None:
        print(f"error: --accent must be a hex colour like FF0033, got {args.accent!r}",
              file=sys.stderr)
        return 1

    out = Path(args.out)
    if out.suffix.lower() not in IMAGE_EXTS:
        print(f"error: unsupported --out {out.suffix!r} - use .png, .jpg or .webp "
              "(for an animated cover use the youtube-cover-video skill)",
              file=sys.stderr)
        return 1
    if not 1 <= args.quality <= 100:
        print("error: --quality must be between 1 and 100", file=sys.stderr)
        return 1
    if args.scale <= 0:
        print("error: --scale must be greater than 0", file=sys.stderr)
        return 1

    image_uri = ""
    image_path = Path(args.image).expanduser() if args.image else None
    if image_path is not None:
        if not image_path.is_file():
            print(f"error: image not found: {image_path}", file=sys.stderr)
            return 1
        image_uri = image_path.resolve().as_uri()

    layout = args.layout or ("photo" if image_uri else "text")
    if layout in ("split", "photo") and not image_uri:
        print(f"warning: --layout {layout} needs a photo - falling back to text",
              file=sys.stderr)
        layout = "text"

    url = build_url(args.title, args.subtitle, args.channel, args.badge, args.emoji,
                    accent, args.theme, layout, image_uri)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        alt = fallback_interpreter()
        if alt:
            print(f"note: {sys.executable} has no playwright - re-running with {alt}",
                  flush=True)
            return subprocess.call([alt, str(Path(__file__).resolve()), *sys.argv[1:]])
        print(f"error: playwright is not installed for {sys.executable}\n"
              "  pip install playwright && playwright install chromium", file=sys.stderr)
        return 1

    width, height = args.size
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                ctx = browser.new_context(
                    viewport={"width": width, "height": height},
                    device_scale_factor=args.scale)
                page = ctx.new_page()
                page.goto(url, wait_until="load")
                page.wait_for_function(
                    "window.__thumb && window.__thumb.ready === true", timeout=20000)
                page.wait_for_timeout(120)  # let the last paint land
                screenshot(page, out, args.quality)
                ctx.close()
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - report any render failure cleanly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    px_w = int(width * args.scale)
    px_h = int(height * args.scale)
    print(f"created: {out.resolve()}{human(out)}  ({px_w}x{px_h}, {layout} layout)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
