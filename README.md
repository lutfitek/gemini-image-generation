# gemini-image-generation

Produces a *consistent set* of illustrations via the Gemini web app, and gets
the files onto disk.

Gemini has no image-generation API, so this is browser-driven. Two problems
dominate that route, and this skill is built around both:

- **Drift** — across a long conversation the model quietly loses the character.
  Fur changes colour, a shirt becomes a sweater, flat graphic shading slides
  into soft gradients. Invisible per-image; obvious in a contact sheet.
- **Extraction** — generated images are backed either by `blob:` URLs (which
  can be read off a canvas) or by `googleusercontent` CDN URLs (CORS-locked,
  canvas taints, no way through from page script). The difference isn't
  visible in the rendered page.

## Approach

```
1. Plan the layout      → decide where text sits BEFORE prompting, so subjects
                          don't end up underneath their own captions
2. Build reference art  → a character/style sheet per recurring element, plus a
                          written "character bible" transcribed from it
3. Generate in batches  → reference sheet + max 3 panels per conversation
4. Extract to disk      → canvas → dataURL → decode, checking BLOB vs CDN first
5. Contact-sheet check  → view the set together, tabulate drift, repair
```

## Contents

| Path | Purpose |
|------|---------|
| `SKILL.md` | The workflow |
| `references/browser-automation.md` | Gemini UI mechanics: click targets, the send-button quirk, the lightbox trap, error recovery |
| `scripts/decode_gemini_image.py` | Saved canvas data-URL → real `.jpg` |
| `scripts/contact_sheet.py` | Labelled contact sheet across a set, for drift review |

## Requirements

- A browser tool that can drive `gemini.google.com`, with the user signed in
- Python with Pillow (`pip install pillow`) for the bundled scripts
