---
name: youtube-thumbnail
description: Generate a YouTube thumbnail image (16:9 1280x720 or 9:16 vertical 1080x1920 for Shorts) with Playwright — renders an HTML/CSS template in headless Chromium and screenshots it to PNG/JPG. Use when the user wants a YouTube thumbnail, a video cover image, a Shorts cover, a vertical9:16 or 16:9 title card, or a thumbnail with a big title plus optional badge, subtitle, channel name, emoji and photo (text-only, split or full-bleed photo layouts).
---

# YouTube Thumbnail

Generate a YouTube thumbnail — 16:9 landscape or **9:16 vertical** — by
rendering `templates/thumbnail.html` in headless Chromium (Playwright) and
taking a screenshot. Everything runs locally: no network, no Canva, Thai
renders correctly. `sample.png` (16:9) and `sample-vertical.png` (9:16) are
outputs of this skill.

For an **animated** cover video (MP4/WebM) use the `youtube-cover-video`
skill instead — it renders the same design language as a motion title card.

## Inputs

| Input     | Required | Default            | Notes |
|-----------|----------|--------------------|-------|
| `title`   | yes      | —                  | `\|` forces a line break, `**word**` paints that word in the accent colour. Otherwise auto-wrapped to ≤ 3 lines (font shrinks as needed). |
| `layout`  | no       | `photo` if `image` is given, else `text` | `text` \| `split` \| `photo` |
| `image`   | no       | hidden             | Local photo file. Required by `split`/`photo` (falls back to `text` with a warning). |
| `subtitle`| no       | hidden             | Small line under the accent rule |
| `channel` | no       | hidden             | Bottom-left, next to the play mark |
| `badge`   | no       | hidden             | Pill above the title, e.g. `NEW`, `EP.07`, `LIVE` |
| `emoji`   | no       | hidden             | Large emoji on the right, e.g. `🤯` — `text` layout only reads best |
| `accent`  | no       | `#FF0033`          | Hex, `#` optional. `FF0000` for exact YouTube red |
| `theme`   | no       | `dark`             | `dark` \| `light` (graphic backgrounds) |
| `size`    | no       | `1280x720`         | `WIDTHxHEIGHT`. Landscape `1280x720`/`1920x1080` (16:9) or portrait `1080x1920` (9:16) — orientation is detected from it |
| `scale`   | no       | `1`                | `2` renders 2560x1440 from the same 1280x720 layout |
| `quality` | no       | `92`               | JPG/WEBP quality, 1–100 |
| `out`     | no       | `thumb.png`        | `.png` \| `.jpg` \| `.jpeg` \| `.webp` |

## Steps

1. Ensure Playwright is installed (see Troubleshooting if not).
2. Run the render script with the user's text:

   ```bash
   python scripts/render_thumbnail.py \
     --title "ทดสอบ Thumbnail | ด้วย **Playwright**" \
     --subtitle "HTML/CSS → PNG แบบ offline" \
     --badge "NEW" \
     --channel "Dart แบบ Dart" \
     --emoji "🤯" \
     --out thumb.png
   ```

   With a photo:

   ```bash
   python scripts/render_thumbnail.py \
     --title "แยก **ซ้าย/ขวา** | ใส่รูป" \
     --image path/to/photo.jpg \
     --layout split \
     --out thumb.png
   ```

3. Verify the output — **read the PNG/JPG you just made** and check:
   - title wrapped sensibly (≤ 3 lines), Thai glyphs intact (no tofu),
     `**highlighted**` words in the accent colour
   - badge / subtitle / channel / emoji appear only when supplied
   - `photo` layout: the left scrim keeps the title readable over the image
   - `split` layout: photo fills the right side edge-to-edge, the accent
     stripe follows the diagonal cut, nothing bleeds past the canvas
   - portrait `--size` (9:16): emoji top-centre, text block clear of the
     brand at the bottom, the split stripe runs edge-to-edge across the top
   - nothing important sits in the bottom-right corner (YouTube draws the
     video duration there)
4. Return the file path to the user.

## Layouts

| Layout  | Composition |
|---------|-------------|
| `text`  | Graphic only: gradient ground, dot grid, corner brackets, a large faint play watermark (hidden when `--emoji` is set). Best with `--emoji`. |
| `split` | Text on the dark left half, photo on the right 48%, cut on a diagonal with an accent stripe along the edge. |
| `photo` | Full-bleed photo with a dark left-to-right scrim; outlined title on top. Best for a real 16:9 photo or screenshot. |

Landscape composition — each layout also has a vertical variant (below).

`split`/`photo` without `--image` prints a warning and falls back to `text`.
`--image` that does not exist is a hard error (exit 1).

## Vertical (9:16 / Shorts)

Pass a portrait `--size` and the composition switches automatically — the
template reads the render viewport (`height > width` ⇒ `data-orient="vertical"`),
so there is no extra flag:

```bash
python scripts/render_thumbnail.py \
  --title "Shorts 9:16 | แนวตั้ง" \
  --badge "NEW" \
  --size 1080x1920 \
  --out short.png
```

| Layout  | Vertical composition |
|---------|----------------------|
| `text`  | Emoji (if any) top-centre, text block centred in the lower half, corner brackets scaled up, play watermark hidden |
| `split` | Photo fills the **top 48%**, cut on a shallow diagonal with the accent stripe, text block centred at 74% height |
| `photo` | Full-bleed photo, **bottom-up** scrim, text block centred at 73% height, outlined title |

Vertical specifics:

- Type scale is bigger — title `9.2vw` vs `6.6vw` landscape — because the
  canvas is narrower, and badge/subtitle/brand/rule scale up with it.
- The landscape right-side watermark is hidden (it would collide); corner
  brackets grow to `9vw` with a 7px stroke.
- Safe zones: keep text off the **right edge** (Shorts like/comment rail)
  and out of the **bottom ~10%** (channel + title overlay). The channel
  name already sits bottom-left and the text block never reaches the brand.
- Non-square, non-16:9 sizes (e.g. `1080x1350`) still render — orientation
  only flips when height exceeds width.

## Text markup

- `|` in the title forces a line break: `--title "บรรทัดแรก | บรรทัดสอง"`.
- `**word**` paints `word` in the accent colour.
- Long titles are greedily wrapped to **at most 3 lines**; the font shrinks
  by 10% per attempt down to 55% before wrapping more.
- Titles in `split`/`photo` get a dark outline (`-webkit-text-stroke` +
  `paint-order`) plus a drop shadow so they read on any photo.

## Design system

Defined in `templates/thumbnail.html` as CSS custom properties:

| Token         | Value                    | Usage |
|---------------|--------------------------|-------|
| `--accent`    | `#FF0033`                | Badge, rule, corner marks, play mark, split stripe, `**highlighted**` words |
| `--accent-2`  | `#2F6BFF`                | Second background glow |
| `--bg-0`/`--bg-1` | `#0A0D12` / `#182231` | Ground and radial highlight |
| `--fg`/`--fg-muted` | `#FFFFFF` / 78% white | Title and subtitle |
| `--stroke`    | `#05070B`                | Title outline over photos (always dark, both themes) |
| `--font`      | Google Sans, Product Sans, Noto Sans Thai, Noto Sans, Segoe UI | Type stack — Noto Sans Thai guarantees Thai glyphs |

`--theme light` swaps `--bg-0`, `--bg-1`, `--fg`, `--line` and `--shade`.
To re-skin, edit the `:root` block in `templates/thumbnail.html`.

## Layout rules

- Everything is sized in `vw`/`vh` + percentages, so any `--size` re-flows
  without edits. Orientation follows `--size`: portrait ⇒ vertical rules,
  otherwise the landscape composition below.
- Landscape content block: `left: 7%`, vertically centred, `width: 66%`
  (`text`), `56%` when an emoji is present, `44%` (`split`), `60%` (`photo`).
- Vertical content block: `left: 7%`, `width: 86%`, centred at `54%`/`61%`
  (`text`, without/with emoji), `74%` (`split`), `73%` (`photo`).
- Brand sits `bottom: 6.5%` landscape / `bottom: 5%` vertical on the left;
  corner brackets sit inside a 3.4% margin (`text` layout only).
- Safe zones: keep text out of the **bottom-right** (duration overlay) and
  the **bottom-left/centre** of the YouTube watch page (title bar on
  hover). For Shorts also keep it off the **right edge** (action rail) and
  the **bottom ~10%**. The channel name is short by design.

## Sizes and file weight

- `1280x720` is YouTube's minimum thumbnail size and the default.
- `--size 1080x1920` is the 9:16 vertical / YouTube Shorts cover.
- `--size 1920x1080` renders a larger source; YouTube downscales it.
- `--scale 2` keeps the chosen layout but rasterises at 2× (2560x1440) —
  sharper text on high-DPI displays. PNG stays well under YouTube's 2 MB
  upload limit; use `--out thumb.jpg` (or `--quality 85`) if it does not.
- Only `--size` changes the layout proportions **and orientation**;
  `--scale` only changes raster resolution.

## Troubleshooting

- `ModuleNotFoundError: playwright` → the script already retries with another
  Python that has it (the interpreter behind `pip`, the `py` launcher, a
  system install). If that also fails, install into the interpreter you are
  using: `pip install playwright && playwright install chromium`.
- `error: image not found` → pass a real local path; the photo is handed to
  the template as a `file://` URI, so it must exist before rendering.
- `split`/`photo` shows only the graphic → you forgot `--image` (warning:
  falling back to text). Re-run with a photo.
- Thai shows tofu boxes → install Noto Sans Thai; the template falls back
  through the stack but the font must exist on the system.
- Title overflows or wraps badly → shorten it, or force breaks with `|`
  (`--title "บรรทัดแรก | บรรทัดสอง"`).
- Text unreadable over the photo → use `--layout photo` (it adds the scrim
  and outline) instead of putting text over `split`'s photo side.
- Portrait size still shows the landscape composition → the size must have
  height > width (`--size 1080x1920`); orientation is auto-detected from
  the viewport.
- Vertical text collides with the brand → shorten the subtitle or the
  title (≤ 3 lines); the block is centred, so fewer lines give it room.
- Output too big → `--out thumb.jpg --quality 85`.
- Wrong interpreter / no Chromium → `playwright install chromium`.
