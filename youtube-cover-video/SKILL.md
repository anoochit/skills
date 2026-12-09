---
name: youtube-cover-video
description: Create a YouTube cover video (animated title card / intro) with Playwright — renders an HTML/CSS animation in headless Chromium and records it to MP4 or WebM, and can also emit a still YouTube thumbnail (PNG/JPG). Use when the user wants a YouTube video cover, an intro or title-card video, an animated thumbnail, or a 16:9 YouTube thumbnail built from a title plus optional subtitle, channel name and badge.
---

# YouTube Cover Video

Generate a 16:9 YouTube cover video by rendering `templates/cover.html` in
headless Chromium and recording the animation, then muxing it to MP4 with
ffmpeg. The same template also produces a single still frame — the YouTube
thumbnail. `sample.png` and `sample.mp4` are outputs of this skill.

Everything runs locally: no network, no Canva, Thai renders correctly.

## Inputs

| Input         | Required | Default        | Notes |
|---------------|----------|----------------|-------|
| `title`       | yes      | —              | `\|` forces a line break, `**word**` paints that word in the accent colour. Otherwise auto-wrapped to ≤ 3 lines. |
| `subtitle`    | no       | hidden         | Line under the title |
| `channel`     | no       | hidden         | Bottom-left, next to the play mark |
| `badge`       | no       | hidden         | Pill above the title, e.g. `NEW`, `EP.07`, `LIVE` |
| `accent`      | no       | `#FF0033`      | Hex, `#` optional. `FF0000` for exact YouTube red |
| `theme`       | no       | `dark`         | `dark` \| `light` |
| `duration`    | no       | `6`            | Seconds of animation |
| `size`        | no       | `1920x1080`    | `WIDTHxHEIGHT` |
| `out`         | no       | `cover.mp4`    | `.mp4`/`.webm` = video; `.png`/`.jpg` = still only |
| `poster`      | no       | —              | Also save a still frame (PNG/JPG) |
| `poster-size` | no       | same as `size` | Thumbnail render size |
| `poster-at`   | no       | end of video   | Seconds — grab any moment |
| `mode`        | no       | `record`       | `record` \| `frames` |
| `fps`         | no       | source / `30`  | Source rate in `record`, `30` in `frames` |
| `crf`, `preset` | no     | `18`, `medium` | x264 quality / speed |
| `lead-in`     | no       | `0.4`          | `record`: plain background before the animation |
| `tail`        | no       | `0.6`          | `record`: hold on the final frame |

## Steps

1. Ensure Playwright is installed (see Troubleshooting if not).
2. Run the render script:

   ```bash
   python scripts/render_cover.py \
     --title "YouTube Cover Video ด้วย **Playwright**" \
     --subtitle "แอนิเมชัน HTML/CSS → MP4 แบบ offline" \
     --channel "Dart แบบ Dart" \
     --badge "NEW" \
     --out cover.mp4 \
     --poster thumb.jpg
   ```

3. Verify the output, then return the path(s):
   - read the poster PNG/JPG: title wrapped sensibly, Thai glyphs intact
     (no tofu), badge/subtitle/channel present only when supplied,
     nothing collides with the corner marks or the bottom progress bar.
   - check the video: MP4 exists, `ffprobe`/`ffmpeg -i` reports 16:9 and
     about `lead-in + duration + tail` seconds, no white flash at frame 0.

## Two render modes

- **`record` (default)** — Playwright's own video recorder. Fast (a 6 s
  1080p clip takes a few seconds). The capture rate is Chromium's
  screencast rate, typically **25 fps**; total length is
  `lead-in + duration + tail`. The script detects the blank
  `about:blank` frames Playwright records before the first paint and
  drops them automatically (you will see `dropped N leading frame(s)`).
- **`frames`** — seeks the animation and screenshots every frame, then
  ffmpeg assembles them. Gives an **exact `--fps`** with no capture
  jitter, at roughly 1 s per 4 frames at 1080p. Use this when the frame
  rate must be exact (30/60) or when recording looks juddery.

## Still image only (thumbnail)

An image extension on `--out` skips the video entirely:

```bash
python scripts/render_cover.py \
  --title "Thumbnail เท่านั้น" --channel "Dart แบบ Dart" \
  --size 1280x720 --out thumb.jpg
```

`1280x720` is YouTube's minimum thumbnail size. `--poster-at 2.5` grabs a
mid-animation moment instead of the settled final frame.

## Design system

Defined in `templates/cover.html` as CSS custom properties:

| Token         | Value                    | Usage |
|---------------|--------------------------|-------|
| `--accent`    | `#FF0033`                | Badge, rule, corner marks, watermark, progress bar, `**highlighted**` words |
| `--accent-2`  | `#2F6BFF`                | Second background glow |
| `--bg-0`/`--bg-1` | `#0A0D12` / `#182231` | Ground and radial highlight |
| `--fg`/`--fg-muted` | `#FFFFFF` / 72% white | Title and subtitle |
| `--font`      | Google Sans, Product Sans, Noto Sans Thai, Noto Sans, Segoe UI | Type stack — Noto Sans Thai guarantees Thai glyphs |

`--theme light` swaps `--bg-0`, `--bg-1`, `--fg`, `--line` and `--shade`.
To change the look, edit the `:root` block; to re-skin entirely, copy the
block into a new `html.light`-style selector and add a `--theme` value.

## Layout rules

- Everything is sized in `vw`/`vh`, so any 16:9 `--size` re-flows without
  edits. Non-16:9 sizes still render, but the composition is designed for 16:9.
- Content block: `left: 7%`, `top: 47%` (vertically centred), `width: 70%`.
- The title is measured on a canvas and greedily wrapped to **at most 3
  lines**; if a wrap still needs more, the font shrinks by 10% per attempt
  down to 60%. Explicit `|` line breaks skip the wrapper.
- Brand sits `bottom: 7.5%`, the progress bar hugs `bottom: 0`, corner
  marks sit inside a 3.6% margin.

## Animation timeline

All timings are fractions of `--duration` and start after `--lead-in`:

| Time | Element |
|------|---------|
| 0.03 | Badge pops in |
| 0.06 + 0.075·*i* | Title line *i* — clip-path wipe + rise (step 0.09 for ≤ 2 lines) |
| after last line | Accent rule scales out from the left, then subtitle (+0.06), then brand (+0.13) |
| 0.08 / 0.14 | Corner marks scale in |
| 0.18 | Watermark play mark fades up |
| 0 → 1.0 | Bottom progress bar, linear |
| always | Background glows drift on a `--dur × 3` loop; dot grid pans |

Background motion is continuous, so it is safe to seek to any time — that is
what `--mode frames` and `--poster-at` rely on.

## Troubleshooting

- `ModuleNotFoundError: playwright` → the script already retries with another
  Python that has it (the interpreter behind `pip`, the `py` launcher, a
  system install). If that also fails, install into the interpreter you are
  using: `pip install playwright && playwright install chromium`.
- `no ffmpeg with libx264 found` → MP4 is impossible, the script writes a
  `.webm` instead. Install ffmpeg (`winget install ffmpeg`,
  `apt install ffmpeg`). Playwright's bundled ffmpeg under
  `%LOCALAPPDATA%\ms-playwright\ffmpeg-*` is WebM-only and is only used as
  a last resort.
- White flash at the head of the video → it is trimmed automatically; if
  one survives on a slow machine, raise `--lead-in` to `0.8`.
- Juddery playback → re-render with `--mode frames --fps 30`.
- Thai shows tofu boxes → install Noto Sans Thai; the template falls back
  through the stack but the font must exist on the system.
- Title overflows or wraps badly → shorten it, or force breaks with `|`
  (`--title "บรรทัดแรก | บรรทัดสอง"`).
- Video length is off → `record` mode is `lead-in + duration + tail`
  minus the trimmed flash frames; `frames` mode is exactly `duration`.
