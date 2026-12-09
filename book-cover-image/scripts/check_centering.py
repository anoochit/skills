"""Dev check: verify the emoji's ink lands where the layout aims it.

Renders each case twice — once with the emoji, once with a blank emoji — and
diffs the PNGs to locate the emoji's real ink bounding box. Both renders carry
the ?debug=1 magenta marker at the target y, so the check compares the ink
centre against the marker rather than against the cover centre (the emoji is
deliberately parked low, like the reference cover).

Optional QA tool; needs Pillow on top of the usual Playwright install:

    python scripts/check_centering.py
"""

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops

PY = sys.executable
TMP = Path(os.environ["TEMP"])

CASES = [
    ("ink", (2480, 3508), {
        "kicker": "คู่มือสายลุย ฉบับใช้งานจริง",
        "title": "เขียนแอป Flutter แบบ Dart",
        "subtitle": "คู่มือสร้างแอปข้ามแพลตฟอร์มตั้งแต่เริ่มต้นจนถึงใช้งานจริง",
        "author": "Anuchit Chalothorn",
        "emoji": "🚀",
    }),
    ("paper", (2480, 3508), {
        "title": "คู่มือวิศวกรรมซอฟต์แวร์สำหรับผู้เริ่มต้น: ตั้งแต่พื้นฐานการเขียนโปรแกรม "
                 "สถาปัตยกรรมระบบ ไปจนถึงการทดสอบและดูแลระบบในองค์กรขนาดใหญ่",
        "subtitle": "เล่ม 1 จาก 3",
        "emoji": "🧠",
    }),
    ("ocean", (1240, 1754), {"title": "Dart ทำแอปได้เร็ว สาย และลื่นไหล", "emoji": "⚡"}),
]


def render(out: Path, theme: str, size, kw: dict, emoji: str) -> None:
    cmd = [PY, "scripts/render_cover.py", "--title", kw["title"], "--theme", theme,
           "--out", str(out), "--size", "%dx%d" % size, "--emoji", emoji, "--debug"]
    for key in ("kicker", "subtitle", "author"):
        if key in kw:
            cmd += ["--" + key, kw[key]]
    subprocess.run(cmd, check=True, capture_output=True)


def rows_of(diff: Image.Image, threshold: int) -> list:
    w, h = diff.size
    px = diff.load()
    return [y for y in range(h)
            if sum(1 for x in range(0, w, 4) if px[x, y] > threshold) >= 3]


def marker_row(img: Image.Image) -> int:
    """Row of the magenta ?debug=1 target line."""
    w, h = img.size
    px = img.load()
    hits = [y for y in range(h)
            if sum(1 for x in range(0, w, 8)
                   if px[x, y][0] > 200 and px[x, y][2] > 200
                   and px[x, y][1] < 90) > (w // 8) * 0.8]
    if not hits:
        raise SystemExit("FAIL: debug marker line not found")
    return sum(hits) // len(hits)


failures = 0
for theme, size, kw in CASES:
    with_emoji = TMP / "check-with.png"
    without = TMP / "check-without.png"
    render(with_emoji, theme, size, kw, kw.get("emoji", "\U0001F4D6"))
    render(without, theme, size, kw, " ")

    a = Image.open(with_emoji).convert("RGB")
    b = Image.open(without).convert("RGB")
    target = marker_row(a)

    diff = ImageChops.difference(a, b)
    # max per-channel difference (luminance would under-report saturated emoji)
    r, g, bl = diff.split()
    diff = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    ink = rows_of(diff, 120)
    # the ?debug marker sits at the target row in both renders — ignore it
    ink = [y for y in ink if abs(y - target) > 3]
    h = diff.size[1]
    if not ink:
        print(f"{theme:6s} {size[0]}x{size[1]}  FAIL: no emoji ink found")
        failures += 1
        continue
    center = (ink[0] + ink[-1]) / 2
    delta = center - target
    tol = h * 0.015         # 1.5% of the cover height
    status = "ok" if abs(delta) <= tol else "FAIL"
    if status == "FAIL":
        failures += 1
    print(f"{theme:6s} {size[0]}x{size[1]}  ink {ink[0]}..{ink[-1]}  "
          f"center {center:.1f}  target {target} ({100 * target / h:.1f}%)  "
          f"delta {delta:+.1f}px  {status}")

sys.exit(1 if failures else 0)
