#!/usr/bin/env python3
"""Render a YouTube cover video (animated title card) with Playwright.

Records an HTML/CSS animation in headless Chromium to a video (MP4/WebM),
or renders frame-by-frame for exact frame rates, and can also emit a still
YouTube thumbnail (PNG/JPG).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlencode

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "templates" / "cover.html"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
H264_EXTS = {".mp4", ".mov", ".m4v"}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HEX_RE = re.compile(r"^(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")


def parse_size(value: str) -> tuple[int, int]:
    try:
        w, h = value.lower().split("x")
        w, h = int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError(f"size must look like 1920x1080, got {value!r}")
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


def build_url(title, subtitle, channel, badge, accent, theme, dur, instant, lead) -> str:
    params = {
        "title": title,
        "subtitle": subtitle,
        "channel": channel,
        "badge": badge,
        "accent": accent,
        "theme": theme,
        "dur": f"{dur:g}",
        "lead": f"{lead:g}",
        "instant": "1" if instant else "0",
    }
    return TEMPLATE.as_uri() + "?" + urlencode(params)


# ---------------------------------------------------------------- ffmpeg ---

_ENC_CACHE: dict[str, str] = {}


def _probe(cmd: list[str], timeout: int = 40) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout,
                           encoding="utf-8", errors="replace",
                           creationflags=NO_WINDOW)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""


def has_encoder(ffmpeg: str, name: str) -> bool:
    if ffmpeg not in _ENC_CACHE:
        _ENC_CACHE[ffmpeg] = _probe([ffmpeg, "-hide_banner", "-encoders"])
    return name in _ENC_CACHE[ffmpeg]


def playwright_ffmpeg() -> list[str]:
    """Locate the ffmpeg build that ships with Playwright (webm/vp9 only)."""
    roots: list[Path] = []
    env = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env:
        roots.append(Path(env))
    if os.environ.get("LOCALAPPDATA"):
        roots.append(Path(os.environ["LOCALAPPDATA"]) / "ms-playwright")
    roots.append(Path.home() / ".cache" / "ms-playwright")
    roots.append(Path.home() / "Library" / "Caches" / "ms-playwright")

    found: dict[str, Path] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for d in root.glob("ffmpeg-*"):
            if not d.is_dir():
                continue
            for f in d.iterdir():
                if f.is_file() and f.name.startswith("ffmpeg") and f.suffix in ("", ".exe"):
                    found[str(f)] = f
    return sorted(found.values(), key=lambda p: p.parent.name, reverse=True)


def find_ffmpeg(encoder: str | None = None) -> str | None:
    """Prefer a system ffmpeg, then Playwright's bundled one."""
    candidates: list[str] = []
    system = shutil.which("ffmpeg")
    if system:
        candidates.append(system)
    candidates.extend(str(p) for p in playwright_ffmpeg())
    for c in candidates:
        if encoder is None or has_encoder(c, encoder):
            return c
    return None


def run_ffmpeg(cmd: list[str]) -> None:
    print("  $ " + " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, encoding="utf-8",
                       errors="replace", creationflags=NO_WINDOW)
    if r.returncode != 0:
        tail = ((r.stderr or "") + (r.stdout or "")).strip().splitlines()[-15:]
        raise RuntimeError("ffmpeg failed:\n" + "\n".join(tail))


# --------------------------------------------------- playwright rendering ---

def wait_go(page) -> None:
    """Block until the template has applied its animation timings."""
    page.wait_for_function("window.__cover && window.__cover.go === true", timeout=20000)


def record_video(browser, url, width, height, duration, lead, tail):
    """Record the CSS animation with Playwright's built-in video recorder."""
    tmp = Path(tempfile.mkdtemp(prefix="ytcover-"))
    ctx = browser.new_context(viewport={"width": width, "height": height},
                              record_video_dir=str(tmp),
                              record_video_size={"width": width, "height": height})
    page = ctx.new_page()
    page.goto(url, wait_until="load")
    wait_go(page)
    page.wait_for_timeout(int(round((duration + tail) * 1000)))
    video = page.video
    ctx.close()

    raw = Path(video.path()) if video is not None else None
    if raw is None or not raw.is_file():
        candidates = sorted(tmp.glob("*.webm"))
        raw = candidates[0] if candidates else None
    if raw is None:
        raise RuntimeError("Playwright did not produce a video file")
    return raw, tmp


def encode_frames(browser, url, width, height, duration, fps, out, crf, preset):
    """Seek the animation frame by frame and assemble with ffmpeg (exact fps)."""
    ext = out.suffix.lower()
    if ext == ".webm":
        encoder = find_ffmpeg("libvpx-vp9") or find_ffmpeg("libvpx")
    else:
        encoder = find_ffmpeg("libx264")
    if not encoder:
        raise RuntimeError("no ffmpeg found that can encode " + ext +
                           "\n  install ffmpeg, or use --mode record --out cover.webm")

    tmp = Path(tempfile.mkdtemp(prefix="ytcover-frames-"))
    frame_dir = tmp / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)

    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    page.goto(url, wait_until="load")
    wait_go(page)

    count = max(1, int(round(duration * fps)))
    for i in range(count):
        page.evaluate("(t) => window.__cover.seek(t)", i / fps)
        page.screenshot(path=str(frame_dir / f"frame_{i:05d}.png"))
    ctx.close()

    if ext == ".webm":
        if has_encoder(encoder, "libvpx-vp9"):
            codec = ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0",
                     "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"]
        else:
            codec = ["-c:v", "libvpx", "-b:v", "2M", "-crf", "12"]
    else:
        codec = ["-c:v", "libx264", "-preset", preset, "-crf", str(crf)]

    cmd = [encoder, "-y", "-framerate", str(fps), "-i",
           str(frame_dir / "frame_%05d.png")] + codec + ["-pix_fmt", "yuv420p", "-an"]
    if ext in H264_EXTS:
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(out))
    run_ffmpeg(cmd)
    return tmp, count


def make_poster(browser, url, width, height, at, out):
    """Render a single still frame — the YouTube thumbnail / cover image."""
    out.parent.mkdir(parents=True, exist_ok=True)
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    page.goto(url, wait_until="load")
    wait_go(page)
    page.evaluate("(t) => window.__cover.seek(t)", at)
    page.wait_for_timeout(60)

    ext = out.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        page.screenshot(path=str(out), type="jpeg", quality=92)
    elif ext == ".webp":
        page.screenshot(path=str(out), type="webp", quality=92)
    else:
        page.screenshot(path=str(out), type="png")
    ctx.close()
    return out


def _sample_frames(path: Path, count: int = 12, w: int = 16, h: int = 9) -> list[bytes]:
    """Decode the first `count` frames as tiny grayscale thumbnails."""
    ff = find_ffmpeg()
    if not ff:
        return []
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-vf", f"select=lt(n\\,{count}),scale={w}:{h},format=gray",
           "-vsync", "0", "-frames:v", str(count), "-an",
           "-f", "rawvideo", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=90, creationflags=NO_WINDOW)
    except Exception:
        return []
    data = r.stdout or b""
    size = w * h
    return [data[i * size:(i + 1) * size] for i in range(len(data) // size)]


def leading_flash(path: Path) -> int:
    """Count leading frames of the blank pre-render white flash (0 when clean).

    Playwright starts recording at context creation, so the first frame or two
    are the un-painted about:blank page. The real background differs from them
    by more than a flat-to-gradient step; a clean recording never does.
    """
    frames = _sample_frames(path)
    if len(frames) < 2:
        return 0
    base = frames[0]
    for i in range(1, len(frames)):
        other = frames[i]
        diff = sum(abs(a - b) for a, b in zip(base, other)) / len(base)
        if diff > 10:
            return i
    return 0


def finalize_video(raw, out, fps, crf, preset):
    out.parent.mkdir(parents=True, exist_ok=True)
    ext = out.suffix.lower()

    trim = leading_flash(raw)
    if trim:
        print(f"  dropped {trim} leading frame(s) of pre-render flash")
    vf = f"select=gte(n\\,{trim}),setpts=PTS-STARTPTS" if trim else None

    if ext == ".webm":
        encoder = find_ffmpeg("libvpx-vp9") or find_ffmpeg("libvpx")
        if encoder is None:
            shutil.copyfile(raw, out)
            return out
        if has_encoder(encoder, "libvpx-vp9"):
            codec = ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0",
                     "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"]
        else:
            codec = ["-c:v", "libvpx", "-b:v", "2M", "-crf", "12"]
        cmd = [encoder, "-y", "-i", str(raw)]
        if vf:
            cmd += ["-vf", vf]
        cmd += codec + ["-pix_fmt", "yuv420p", "-an", str(out)]
        run_ffmpeg(cmd)
        return out

    encoder = find_ffmpeg("libx264")
    if not encoder:
        fallback = out.with_suffix(".webm")
        print(f"warning: no ffmpeg with libx264 found - writing {fallback.name} "
              f"instead of {out.name}.\n"
              "         install ffmpeg (winget install ffmpeg / apt install ffmpeg) "
              "for MP4 output.", file=sys.stderr)
        return finalize_video(raw, fallback, fps, crf, preset)

    cmd = [encoder, "-y", "-i", str(raw)]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an"]
    if fps:
        cmd += ["-r", str(fps)]
    cmd.append(str(out))
    run_ffmpeg(cmd)
    return out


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


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Create a YouTube cover video (animated title card) with Playwright.")
    ap.add_argument("--title", required=True,
                    help="Title text. '|' forces a line break, **word** highlights in the accent colour.")
    ap.add_argument("--subtitle", default="", help="Subtitle line under the title")
    ap.add_argument("--channel", default="", help="Channel name, bottom-left next to the play mark")
    ap.add_argument("--badge", default="", help="Badge pill, e.g. NEW or EP.07")
    ap.add_argument("--accent", default="#FF0033", help="Accent colour hex (default #FF0033)")
    ap.add_argument("--theme", choices=("dark", "light"), default="dark",
                    help="Colour scheme (default dark)")
    ap.add_argument("--duration", type=float, default=6.0,
                    help="Length of the animation in seconds (default 6)")
    ap.add_argument("--size", type=parse_size, default=(1920, 1080),
                    help="WIDTHxHEIGHT (default 1920x1080)")
    ap.add_argument("--out", default="cover.mp4",
                    help="Video path (.mp4/.webm) or still image (.png/.jpg) for a thumbnail only")
    ap.add_argument("--poster", default=None,
                    help="Also save a still frame (PNG/JPG) - the YouTube thumbnail")
    ap.add_argument("--poster-size", type=parse_size, default=None,
                    help="Poster size (default: same as --size)")
    ap.add_argument("--poster-at", type=float, default=None,
                    help="Poster time in seconds (default: the final frame)")
    ap.add_argument("--mode", choices=("record", "frames"), default="record",
                    help="record = Playwright video capture, frames = seek + ffmpeg (exact fps)")
    ap.add_argument("--fps", type=int, default=None,
                    help="Frame rate: default 30 in frames mode, source rate in record mode")
    ap.add_argument("--crf", type=int, default=18, help="x264 quality, lower is better (default 18)")
    ap.add_argument("--preset", default="medium", help="x264 preset (default medium)")
    ap.add_argument("--lead-in", type=float, default=0.4,
                    help="Seconds of plain background before the animation starts (record mode)")
    ap.add_argument("--tail", type=float, default=0.6,
                    help="Seconds held on the final frame (record mode)")
    ap.add_argument("--keep-temp", action="store_true", help="Keep the temporary render files")
    args = ap.parse_args()

    if not TEMPLATE.is_file():
        print(f"error: template not found: {TEMPLATE}", file=sys.stderr)
        return 1

    accent = normalize_accent(args.accent)
    if accent is None:
        print(f"error: --accent must be a hex colour like FF0033, got {args.accent!r}",
              file=sys.stderr)
        return 1
    if args.duration < 0.5:
        print("error: --duration must be at least 0.5 seconds", file=sys.stderr)
        return 1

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
    out = Path(args.out)
    still_only = out.suffix.lower() in IMAGE_EXTS
    frame_fps = args.fps or 30

    if not still_only and out.suffix.lower() not in (H264_EXTS | {".webm"}):
        print(f"error: unsupported --out {out.suffix!r} - use .mp4, .webm, .mov, "
              ".m4v for video or .png/.jpg for a still", file=sys.stderr)
        return 1

    record_url = build_url(args.title, args.subtitle, args.channel, args.badge,
                           accent, args.theme, args.duration, False, args.lead_in)
    still_url = build_url(args.title, args.subtitle, args.channel, args.badge,
                          accent, args.theme, args.duration, True, 0.0)

    poster_size = args.poster_size or args.size
    poster_at = args.duration if args.poster_at is None else args.poster_at
    poster_targets: list[Path] = []
    if still_only:
        poster_targets.append(out)
    if args.poster:
        poster_targets.append(Path(args.poster))
    seen: set[str] = set()
    unique_targets: list[Path] = []
    for target in poster_targets:
        key = str(target.resolve())
        if key not in seen:
            seen.add(key)
            unique_targets.append(target)
    poster_targets = unique_targets

    tmp_dirs: list[Path] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                if not still_only:
                    if args.mode == "record":
                        raw, tmp = record_video(browser, record_url, width, height,
                                                args.duration, args.lead_in, args.tail)
                        tmp_dirs.append(tmp)
                        final = finalize_video(raw, out, args.fps, args.crf, args.preset)
                    else:
                        tmp, count = encode_frames(browser, still_url, width, height,
                                                   args.duration, frame_fps, out,
                                                   args.crf, args.preset)
                        tmp_dirs.append(tmp)
                        final = out
                        print(f"rendered {count} frames @ {frame_fps} fps")
                    print(f"created: {final}{human(final)}")

                for target in poster_targets:
                    make_poster(browser, still_url, poster_size[0], poster_size[1],
                                poster_at, target)
                    print(f"poster:  {target.resolve()}{human(target)}")
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - report any render failure cleanly
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        if not args.keep_temp:
            for t in tmp_dirs:
                shutil.rmtree(t, ignore_errors=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
