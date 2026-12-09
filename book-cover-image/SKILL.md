---
name: book-cover-image
description: Create a book cover image with Playwright. Renders an optional kicker line, a title (max 2 lines), an optional subtitle (max 2 lines), one emoji that represents the title parked at the cover's art centre (~65% down), and a split footer — author bottom-left, publisher bottom-right (defaults to "สำนักพิมพ์ก๊อปวาง") — in an A4-portrait (210×297 mm) layout with six color themes, composed to match a reference cover layout. Use when the user wants to generate a book cover, ebook cover, front cover, or ปกหนังสือ from a title/subtitle/author, or asks for a cover image for Google Play Books, EPUB, Kindle or print.
---

# Book Cover Image

Generate an A4-portrait (210 × 297 mm, default `2480x3508` @ 300 DPI) book
cover by rendering an HTML template in headless Chromium via Playwright and
taking a screenshot.

The composition follows the reference cover (`book-promo-image-post/cover.png`):
flat margins of ~10% of the width, a lead-in kicker, a dominant title, a
sub-title block, one large illustration parked in the open lower-middle, and a
one-line credit row just above the trim.

Layout, top to bottom (percentages of the cover height, measured on the
default A4 render — reference values in parentheses):

| Block    | Position        | Reference |
|----------|-----------------|-----------|
| Kicker   | 18 – 21%        | 18.1 – 21.1% |
| Title    | 24 – 29%        | 23.9 – 28.9% |
| Subtitle | 31 – 40%        | 31.9 – 39.8% |
| Emoji    | centred at 64.7%| art centre 64.7% |
| Footer   | 88 – 90%        | 88.3 – 90.2% |

1. **Kicker** (optional) — small muted lead-in above the title (series name,
   setup phrase), 1 line
2. **Title** (large, bold, 1 line preferred, up to 2 lines, auto-shrinks)
3. **Subtitle** (optional, muted, right under the title, up to 2 lines)
4. **Emoji** — one emoji that represents the title, parked at **64.7% of the
   cover height** (the reference's art centre), clamped so it never leaves the
   free band between the text block and the footer, sized like a dominant
   illustration
5. **Footer** — a split row with no rule between the items: **author
   bottom-left**, **publisher bottom-right** (publisher defaults to
   `สำนักพิมพ์ก๊อปวาง`, accent-colored), baseline-aligned

The emoji is positioned by its *ink* (measured through canvas glyph metrics),
not by its line box — color-emoji fonts sit low in the line box, so a naive
flex centering puts the glyph visibly below the aim point.

## Inputs

| Input     | Required | Default                        | Notes                                             |
|-----------|----------|--------------------------------|---------------------------------------------------|
| title     | yes      | —                              | Book title, top block                             |
| kicker    | no       | *(empty — hidden)*             | 1-line lead-in above the title                    |
| subtitle  | no       | *(empty — hidden)*             | Subtitle under the title, up to 2 lines           |
| author    | no       | *(empty — hidden)*             | Bottom-**left**; the publisher then sits alone on the right |
| publisher | no       | `สำนักพิมพ์ก๊อปวาง`             | Bottom-**right**, accent color                      |
| emoji     | no       | `📖`                           | **Choose one that represents the title**          |
| theme     | no       | `ink`                          | `ink` \| `paper` \| `ocean` \| `forest` \| `royal` \| `sunset` |
| accent    | no       | *(per-theme)*                  | 6-digit hex without `#`, e.g. `FBBF24`            |
| output    | no       | `cover.png`                    | PNG path                                          |
| size      | no       | `2480x3508`                    | `WIDTHxHEIGHT`, A4 ratio 1:√2                     |
| scale     | no       | `1.0`                          | Device scale factor; `2` doubles the pixel size   |
| frame     | no       | off                            | Draw the hairline trim frame (the reference has none) |
| debug     | no       | off                            | QA: magenta line at the emoji aim point + printed y |

If the user does not give a publisher, use `สำนักพิมพ์ก๊อปวาง` exactly as
written above.

## Steps

1. Collect title / kicker / subtitle / author from the user. **Pick the emoji
   yourself** — it should read as a visual shorthand for the title (Flutter
   book → 🚀, AI book → 🧠, Dart book → ⚡, cooking → 🍜, …). One emoji only,
   no text.
2. Pick a theme that suits the subject (see table below) — or the user's
   brand color via `--accent`.
3. Ensure Playwright is installed (see Troubleshooting if not).
4. Run the render script:

   ```bash
   python scripts/render_cover.py \
     --title "เขียนแอป Flutter แบบ Dart" \
     --kicker "คู่มือสายลุย ฉบับใช้งานจริง" \
     --subtitle "คู่มือสร้างแอปข้ามแพลตฟอร์มตั้งแต่เริ่มต้นจนถึงใช้งานจริง" \
     --author "อนุชิต ชโลธร" \
     --emoji "🚀" \
     --theme ink \
     --out cover.png
   ```

   Omit `--kicker` / `--subtitle` / `--author` to leave those lines off;
   `--size` is not needed for the A4 default.
5. Verify the PNG (read/open it) and confirm:
   - dimensions match the requested size (default `2480x3508`)
   - kicker/title/subtitle stack in the top 40%, **title 2 lines at most,
     subtitle 2 lines at most**
   - the emoji sits low-middle, centred at ~65% of the height, clear of both
     the subtitle and the footer
   - author is flush bottom-left, publisher flush bottom-right, both sitting
     on the same baseline around 89% of the height
   - Thai characters and the emoji render correctly (no tofu boxes)
6. Return the file path to the user.

### Optional QA

`scripts/check_centering.py` re-renders three cases with and without the
emoji (both with `--debug`), diffs the PNGs to find the emoji's ink box and
compares its centre against the magenta aim line (pass = within 1.5% of the
cover height). Needs Pillow: `pip install pillow`. Run it after changing the
template's layout math. For a one-off look, `--debug` prints the aim point:
`debug: emoji centre at y=2270 (64.7% of height; reference = 64.7%)`.

## Themes

| Theme   | Background gradient        | Accent  | Text   | Feel                          |
|---------|----------------------------|---------|--------|-------------------------------|
| `ink`   | `#0F172A` → `#312E81`      | `#FBBF24` gold   | light  | Default — deep indigo, tech  |
| `paper` | `#FBF7F0` → `#EBE1D0`      | `#9A3412` rust   | dark   | Light, print-like, literary  |
| `ocean` | `#062A3D` → `#0B5E75`      | `#FDBA74` peach  | light  | Cool blue-teal               |
| `forest`| `#0C2A1E` → `#1B5E43`      | `#FDE047` lemon  | light  | Green, nature/health         |
| `royal` | `#1E1B4B` → `#6D28D9`      | `#FDE68A` cream  | light  | Purple, premium              |
| `sunset`| `#4A044E` → `#BE123C`      | `#FCD34D` amber  | light  | Magenta-rose, bold           |

Override the accent without changing theme: `--accent FBBF24`.

## Design System

Defined in `templates/cover.html` as CSS custom properties (`--bg-a`,
`--bg-b`, `--on-bg`, `--on-bg-muted`, `--accent`, `--frame`, `--dot`,
`--glow`, `--title-shadow`) switched by `body[data-theme="…"]`.

- `--title-shadow` is a soft `0 6px 26px rgba(0,0,0,.34)` drop on the kicker,
  title, subtitle and credits so light text lifts off the gradient; the
  `paper` theme sets it to `none` (dark ink on cream needs no halo).
- `--frame` (the trim hairline) is `rgba(…, .32)` at `2px`, inset `3%` —
  **hidden by default** (the reference cover is clean); pass `--frame` to
  draw it. Thick enough to survive A4 @300 DPI when enabled.
- Emoji drop shadow is `drop-shadow(0 .06em .13em rgba(0,0,0,.38))` — in `em`
  so it tracks the emoji size at any canvas size.

Font stack: `'Google Sans', 'Product Sans', 'Noto Sans Thai', 'Noto Sans',
'Segoe UI', Roboto, sans-serif` — Thai is guaranteed by Noto Sans Thai.
Emoji font stack: `'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color
Emoji', 'Twemoji Mozilla'` (color emoji on every OS).

Background = 155° gradient + a soft radial glow behind the emoji + a fine dot
texture.

## Layout Rules

- `.cover` is a flex column with `justify-content: space-between` and
  `padding: 25.5% 10% 13%` (percentages resolve against the width) — text
  block starts ~18% down, credits end ~10% above the trim, side margins ~10%,
  exactly like the reference.
- `.credits` is a flex row, `justify-content: space-between` with
  `align-items: baseline`: author `text-align: left`, publisher
  `text-align: right` (plus `margin-left: auto` so a lone publisher stays on
  the right when no author is given). No rule between them — the reference
  has none.
- `.emoji-wrap` is `position: absolute; inset: 0`, so the emoji's placement is
  independent of how tall the text or footer became, and it sits behind the
  text (`z-index: 0`) so long copy always wins. `placeEmoji()` gives the wrap
  a `translateY` so the emoji's centre lands on **64.7% of the height**,
  clamped into the free band (`band()` = text-block bottom → footer top), and
  `fitEmoji()` shrinks it if that band is too short.
- Type is fluid (`clamp()` in `vw`), sized so A4 @300 DPI lands at the upper
  bound (≈ the reference's proportions): kicker `clamp(18px, 3.8vw, 94px)`,
  title `clamp(46px, 9.2vw, 228px)`, subtitle `clamp(22px, 4.6vw, 114px)`
  (capped at `max-width: 86%`), author `clamp(24px, 3vw, 74px)`, publisher
  `clamp(18px, 2.6vw, 64px)`, emoji `max(120px, min(36vw, 27vh))`.
- The template runs a measured shrink-to-fit pass (`fitLines`): it counts the
  rendered lines (`round(scrollHeight / lineHeight)` — `ceil` false-positives
  on Thai glyph overflow) and steps the font size down 5% at a time until the
  block fits its budget — kicker **1 line**, title **2**, subtitle **2**,
  author **1**, publisher **1** (floors 18/30/20/18/18 px). A block allowed
  more than one line first tries to stay on a single line while it remains at
  ≥72% of its designed size, so short titles stay 1 line and only genuinely
  long ones use the second line. Each pass restarts from the CSS base size,
  so a shrink done against fallback fonts never sticks.

## Sizes

A4 portrait is the default (`2480x3508`, 300 DPI, print-ready):

```bash
python scripts/render_cover.py --title "…" --out cover.png                    # 2480x3508 (A4 @300)
python scripts/render_cover.py --title "…" --out cover.png --size 1240x1754   # A4 @150
python scripts/render_cover.py --title "…" --out cover.png --size 1748x2480   # A4 @200
python scripts/render_cover.py --title "…" --out cover.png --size 1600x2263   # A4 ratio, small file
```

The layout is purely fluid — any `WIDTHxHEIGHT` works (square `1080x1080`,
2:3 `1600x2400`, …); only the screenshot viewport changes.

## Troubleshooting

- `playwright` not installed → `pip install playwright && playwright install chromium`
- Emoji shows as a hollow box (□) → the OS has no color-emoji font. On
  Linux containers install `fonts-noto-color-emoji`; on Windows/macOS it is
  built in.
- Emoji looks too small/large → adjust the `min(36vw, 27vh)` cap in the
  `.emoji` rule of `templates/cover.html`.
- Emoji sits too high/low → the aim point is `0.647 * height` in
  `placeEmoji()`; run with `--debug` to see the magenta line it is aiming at.
- Title shrank too small → it hit the 2-line budget; shorten the title (a
  very long title may end up smaller than the subtitle — that is the 2-line
  rule doing its job) or raise the line budget in `fitLines(…, 2, 30)`.
- Subtitle crowded the title → it is capped at 2 lines and `max-width: 86%`;
  shorten it or raise the `2` in `fitLines(…, 2, 20)`.
- Text overlaps the emoji → only possible with extreme copy; raise the
  `padding` on `.cover` or lower the title font cap in the `.title` rule.
- Emoji not on the aim line → run `python scripts/check_centering.py` (needs
  Pillow) to measure the actual ink centre after any layout change.
- Verify output: PNG exists and dimensions equal `--size` (× `--scale`).
