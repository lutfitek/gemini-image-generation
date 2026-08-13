---
name: gemini-image-generation
description: Generate a consistent *set* of illustrations through the Gemini web app (gemini.google.com) and get the image files onto disk — character/style reference sheets first, then panels in small batches, with drift checks between them. Use this whenever the user wants multiple images that must look like they belong together: children's book or comic panels, storyboards, character art across scenes, product/marketing sets, slide illustrations, game assets. Trigger it as soon as a task involves "generate illustrations", "make images for my book/deck/story", "same character across pages", "keep the style consistent", "the character keeps changing", "regenerate that panel", or extracting/downloading images out of a Gemini chat. Also use it when an image set already exists and the user complains about drift, inconsistency, or mismatched art style, since diagnosing and repairing drift is most of the work. Not for single one-off images where consistency is irrelevant, and not for API-based image generation — this is specifically the browser-driven Gemini web app, which has no image API and a set of UI and CORS quirks that will otherwise cost you a lot of wasted turns.
---

# Gemini Image Generation (web app)

Gemini's image generation has no public API, so producing a set of
illustrations means driving gemini.google.com in a browser. That's workable,
but two things will eat your time if you don't plan for them:

1. **Drift.** Over a long conversation the model quietly loses the thread of
   what your character looks like. Fur turns grey, a shirt becomes a sweater,
   the rendering style slides from flat and graphic to soft and shaded. You
   won't notice per-image — only when you line them up.
2. **Extraction.** Some generated images are reachable from the page and some
   are silently CORS-locked, and the difference isn't visible to the eye.

Everything below exists to get ahead of those two problems.

## The short version

```
1. Plan the layout      → decide where text sits on each panel BEFORE prompting
2. Build reference art  → one character/style sheet per recurring element
3. Generate in batches  → max 3 panels per conversation, seeded by the sheet
4. Extract to disk      → canvas → dataURL → decode (watch for CORS)
5. Contact-sheet check  → view all panels together, catch drift, repair
```

Steps 1–2 feel like overhead when you're eager to start generating. They are
not. A batch of panels built on a reference sheet needs far fewer retries than
a batch built on hope, and regenerating a panel late is expensive because you
have to re-match everything around it.

## 1. Plan the layout before you prompt

If text will be overlaid on these images, decide where it goes *first*, then
prompt for compositions that leave that area open.

The concrete failure this prevents: a panel is generated with the subject on
the right, then the caption panel is also placed on the right, and now the
text sits on top of the character. Regenerating at that point means matching
character and style all over again — much more expensive than having asked for
the subject on the left in the first place.

So write a one-line layout plan per panel before generating anything:

```
p1  text RIGHT  → subject LEFT,  keep right third open/plain
p2  text LEFT   → subject RIGHT, keep left third open/plain
p3  text BOTTOM → subject UPPER, keep lower quarter uncluttered
```

Then bake it into the prompt: *"...composition with the character on the left
and open, uncluttered space across the right third of the frame."*

Also settle aspect ratio here. Gemini honours explicit ratio language well —
`"wide two-page spread, landscape, 2:1 aspect ratio (twice as wide as tall)"`
reliably yields ~1024×506, and the default is 1024×1024 square. State it in
every prompt; it does not persist across a conversation.

## 2. Build reference sheets first

For each recurring character (and for the art style itself), generate a
dedicated reference sheet as the **first message of a conversation**, before
any story panels. A good sheet shows the character from the angles your panels
actually need — if any panel is a back view or a close-up, ask for those views
explicitly, or the model will improvise them later and drift.

Ask for something like: *front view, side view, and back view of the same
character, standing side by side against a plain background, plus a small
colour swatch strip.*

Then **look at the sheet yourself and write a character bible from it** — a
precise, literal description of what you actually see, not what you hoped for:

```
Matt: anthropomorphic rat, upright, stocky pear-shaped body.
  Fur      warm medium taupe-brown, halftone dot shading
  Ears     large + round, dark brown outer, dusty-pink inner
  Muzzle   long and pointed, cream underside, small dark nose
  Eyes     very large, round, white sclera, big black pupils
  Tail     long, curling, segmented, salmon-pink
  Outfit   powder-blue button-up shirt, white collar, SOLID BLACK TIE
  Paws     salmon pink
```

This written bible is what actually travels between conversations. You cannot
usually re-upload the sheet image into a fresh chat, but you can paste an exact
description, and a specific description ("solid black tie", "salmon-pink inner
ears") holds the line far better than a vague one ("a smart rat").

Keep the bible short enough to prepend to every panel prompt without crowding
out the scene description.

### Composition references

Finding a photo or artwork that approximates the framing you want is a useful
way to sharpen your own prompt — it helps you notice that what you actually
mean is "low angle, subject in silhouette against a window". Use it to write a
more precise description of framing, camera angle and staging. Describe the
composition in your own words rather than asking for a specific artist's or
photographer's work to be reproduced.

## 3. Generate in small batches

**Cap each conversation at one reference sheet plus three panels.** Past that,
quality degrades in a specific and recognisable way: the model starts ignoring
style instructions, then begins responding oddly (a real example — it replied
*"Please upload a photo for me to use as a reference"* to a plain generation
request and never recovered). When a conversation gets into that state, no
amount of rephrasing rescues it. Start a fresh chat.

Structure every conversation the same way:

```
msg 1  → reference sheet prompt (full style + character bible)
msg 2  → panel A   "Same character, same art style. New scene: ... <layout> <ratio>"
msg 3  → panel B
msg 4  → panel C
        → new conversation
```

Seeding each conversation with the sheet matters because within a single chat
the model *can* see its own earlier images. That's real visual grounding, and
it's stronger than text alone — which is exactly why you re-pay the cost of
the sheet in every new chat instead of trying to run one long thread.

When you start a fresh conversation mid-book, the first panel prompt must
carry the **full** style description and character bible again, not "same as
before" — the new chat has no memory of the previous one.

### Content filters

Innocuous-looking specifics sometimes trip a filter and the generation fails
with a generic error. A real example: asking for a clock reading **4:20** failed
repeatedly; *"hour hand near 4 and minute hand near 4"* generated immediately.
If a prompt fails more than twice while similar prompts succeed, suspect an
incidental phrase rather than the whole request, and paraphrase the specific
detail.

## 4. Extract images to disk

This is the part with a real trap in it. Read
`references/browser-automation.md` before driving the UI — it covers the click
targets, the lightbox trap, and the error-recovery patterns. The extraction
mechanics are here because they're where things silently go wrong.

Generated images appear in the page as one of two kinds of URL:

- **`blob:` URLs** — same-origin, so you can draw them to a canvas and read the
  pixels back. These extract fine.
- **`googleusercontent.com` CDN URLs** — cross-origin with no CORS headers.
  Drawing one to a canvas taints it and `toDataURL()` throws. `fetch()` fails
  too.

Which kind you get is arbitrary and invisible in the rendered page. **Always
check the URL type before trying to extract**, otherwise you'll misread a CORS
error as a broken script:

```js
(function(){
  const imgs = Array.from(document.querySelectorAll('img'))
    .filter(i => i.src && (i.src.startsWith('blob:') || i.src.includes('googleusercontent')))
    .filter(i => i.naturalWidth > 300);
  window.__imgs = imgs.map(i => i.src);
  return window.__imgs.map((s,i) => ({
    i, w: imgs[i].naturalWidth, h: imgs[i].naturalHeight,
    type: s.startsWith('blob:') ? 'BLOB' : 'CDN'
  }));
})()
```

**The fix for a CDN-backed image is to regenerate that one scene** — ask
Gemini for a fresh version of the same prompt in the same chat. Retries
usually come back blob-backed. It typically takes one or two attempts. Don't
burn time trying to defeat CORS; there's no route through it from page script.

Note the IIFE wrapper and `window.` assignment above: the JS eval context
persists between calls, so a bare `const imgs = ...` will throw
`Identifier 'imgs' has already been declared` on your second call. Wrapping in
a function and stashing state on `window` avoids that.

Then extract one image at a time:

```js
(async () => {
  const img = new Image();
  const loaded = new Promise((res, rej) => { img.onload = res; img.onerror = rej; });
  img.src = window.__imgs[INDEX];
  await loaded;
  const c = document.createElement('canvas');
  c.width = img.naturalWidth; c.height = img.naturalHeight;
  c.getContext('2d').drawImage(img, 0, 0);
  return c.toDataURL('image/jpeg', 0.92);
})()
```

The returned data URL is far larger than the tool output limit, so the harness
writes it to a file and hands you the path instead. That's expected, not an
error. Decode it with the bundled script:

```bash
python scripts/decode_gemini_image.py <saved-tool-result.txt> <out.jpg>
```

## 5. Check for drift before you build anything

Individual panels almost always look fine. Drift only becomes visible in
comparison, so make the comparison cheap:

```bash
python scripts/contact_sheet.py <images-dir> -o _contact_sheet.jpg
```

View the sheet and check each recurring element against the bible — fur/hair
colour, garment and its colour, accessories, and separately the *rendering
style* (line weight, shading, palette, level of detail). Style drift is easy to
miss because each panel looks competent on its own; a panel that has slid from
flat graphic shapes into soft gradient shading is still a nice picture, just
not from the same book.

Record what you find as a short table before fixing anything — it keeps you
from regenerating panels that were actually fine:

| panel | fur | outfit | style | verdict |
|-------|-----|--------|-------|---------|
| cover | brown ✓ | blue shirt + black tie ✓ | flat graphic ✓ | anchor |
| p1 | brown ✓ | **mint sweater, no tie** ✗ | flat ✓ | regenerate |
| p4 | **grey** ✗ | blue shirt | **fine-line, muted** ✗ | regenerate |

Pick whichever panel best matches the brief as the **anchor**, and describe
that one in the bible. The majority rendering isn't automatically right — check
it against what the user actually asked for, since a cluster of panels can
drift together.

Then regenerate the failures in fresh batches of three, each seeded with the
sheet, and re-run the contact sheet. Repeat until the set holds together.

## Bundled scripts

| script | what it's for |
|--------|---------------|
| `scripts/decode_gemini_image.py` | Turn a saved canvas data-URL tool result into a real `.jpg` |
| `scripts/contact_sheet.py` | Build a labelled contact sheet across a set of images for drift review |

## Reference

- `references/browser-automation.md` — driving the Gemini UI: reliable click
  targets, the send-button quirk, the lightbox trap, error recovery, and when
  to abandon a conversation. Read it before your first browser interaction.
