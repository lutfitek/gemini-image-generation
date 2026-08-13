# Driving the Gemini web UI

The Gemini chat UI is a dense single-page app, and a lot of its clickable area
sits directly under the image you just generated. Most wasted turns come from
clicking the wrong pixel, or from typing into a box that didn't take focus.
The patterns below are what actually holds up.

## Contents

- [Opening the pane](#opening-the-pane)
- [The core interaction loop](#the-core-interaction-loop)
- [Click by ref, never by coordinate](#click-by-ref-never-by-coordinate)
- [The lightbox / image-editor trap](#the-lightbox--image-editor-trap)
- [Waiting for generation](#waiting-for-generation)
- [Error recovery](#error-recovery)
- [When to abandon a conversation](#when-to-abandon-a-conversation)
- [Lazy-loaded images](#lazy-loaded-images)
- [Tool limits worth knowing](#tool-limits-worth-knowing)

## Opening the pane

```
preview_start {"url": "https://gemini.google.com/app"}
```

If `computer{action:"screenshot"}` returns *"the Browser pane is not displayed,
so the page is not compositing frames"*, the pane exists but isn't visible on
the user's screen — you cannot fix this from your side. Ask the user to open
the Browser pane, and continue once they confirm.

`read_page` still works when screenshots don't, so you can often keep making
progress on ref-based interactions while blind. Verify visually before
committing to results.

The user must already be signed in. If `get_page_text` shows a "Sign in"
link, stop and ask them to sign in rather than attempting it yourself.

## The core interaction loop

Every prompt submission follows the same five beats. Skipping the verification
read is the single most common source of lost turns.

```
1. read_page  filter=interactive     → find the textbox ref
2. computer   left_click  ref=<textbox>
3. computer   type        text=<prompt>
4. read_page  filter=interactive     → CHECK: did a "Send message" button appear?
5. computer   left_click  ref=<send button>
```

**Step 4 is not optional.** Typing into this app silently fails often enough
that you should treat it as expected. The reliable tell is that a
`button "Send message"` only appears in the accessibility tree once the box
actually contains text. If it isn't there, the text didn't land: click the
textbox ref again and retype. A screenshot also works as a check, but the
`read_page` you need for the send-button ref does both jobs at once.

Pressing Enter does **not** reliably submit. Use the Send button.

### When the accessibility tree lies

Occasionally the click-type-click sequence above goes through every motion
correctly — ref resolves, `read_page` shows the Send button, the click lands —
and the prompt still just sits in the composer unsent. This is different from
the silent-typing failure above: the button genuinely exists and is enabled,
it just doesn't fire. It seems tied to focus timing right after a chat first
loads, and no amount of retrying the same `computer` click breaks the cycle.

The composer here is a Quill rich-text editor (`div.ql-editor`), not a plain
`<textarea>`, which is worth knowing because it means you can verify and drive
it directly through JS when the UI tools stall:

```js
// Verify text actually landed (ground truth, more reliable than the a11y tree):
document.querySelector('.ql-editor').innerText

// If ctrl+a / Delete doesn't clear it, select-all via a real triple-click
// (computer{action:"triple_click"}) instead, then type over the selection.

// If computer{action:"left_click"} on the Send ref isn't firing it, dispatch
// a real click directly on the element:
document.querySelector('button[aria-label*="Send" i]').click()
```

After a JS-dispatched click, confirm it actually sent by checking the editor
went blank (`.ql-editor` gets class `ql-blank`) or that the URL changed from
`/app` to `/app/<chat-id>` — `get_page_text` can lag behind the real DOM state
by a few seconds and will otherwise make you think nothing happened.

## Click by ref, never by coordinate

`read_page --filter interactive` gives refs like `ref_35`. Use them.

Coordinate clicks are unreliable here for a structural reason: the composer
sits directly beneath the most recently generated image, the layout shifts as
content streams in, and a coordinate that was over the text box a moment ago
can land on the image. Clicking an image opens the editor overlay (see below),
which then swallows your next few interactions.

Refs do go stale after the page updates, so re-read before each click rather
than reusing a ref from several steps back.

## The lightbox / image-editor trap

Symptom: the screenshot goes mostly dark, showing one large image with a
colour-swatch row, `Sketch` and `Text` tool buttons, and a `Save` button.
You've opened the image editor by clicking an image.

Do not try to click the back arrow by coordinate. Read the page and close it
properly — there's a `dialog "Lightbox showing the image in a larger version"`
containing a `button "Close"`:

```
read_page filter=interactive     → find the Close ref inside the dialog
computer  left_click ref=<close>
```

Your typed prompt usually survives this, so after closing, re-read and click
Send rather than retyping from scratch.

## Waiting for generation

Image generation runs roughly 15–30 seconds, occasionally longer. The header
shows *"Creating your image"* while in flight.

`computer{action:"wait"}` caps at 10 seconds, so poll:

```
wait 10 → screenshot → still "Creating your image"? → wait 10 → screenshot ...
```

Give it up to about 40 seconds before treating it as failed. Ending the poll
early and re-sending produces duplicate generations that clutter the chat and
make later image enumeration ambiguous.

## Error recovery

Two failure messages show up regularly:

- *"I encountered an error doing what you asked. Could you try again?"*
- *"Sorry, something went wrong. Please try your request again."*

There's a `Redo` button, and a `Try again` item in its menu. **In practice
these tend to fail repeatedly on the same prompt** — they appear to replay the
identical request into the same failing state.

What actually works is sending the prompt again as a **new message**, lightly
rephrased:

```
"Please try that scene again: <scene description>. Same character, same art style."
```

If a specific prompt fails two or three times while others succeed, suspect a
content filter on an incidental detail rather than a transient fault, and
paraphrase that detail (see the content-filter note in SKILL.md).

## When to abandon a conversation

A conversation can enter a state it won't come back from. The clearest tell is
a nonsensical reply to a straightforward generation request — the real example
was *"Please upload a photo for me to use as a reference"* in response to a
plain text-to-image prompt, after which every retry in that chat failed.

Don't try to argue it back. Open a fresh chat and re-establish the style and
character bible in the first message. This is a large part of why the
three-panels-per-conversation cap in SKILL.md exists: short conversations
rarely reach this state.

Navigating to the chat's own URL (`https://gemini.google.com/app/<chat-id>`)
reloads it cleanly and will clear a *stuck UI* — a hung spinner, a jammed
composer — even though it won't repair a genuinely confused conversation.

## Lazy-loaded images

Images further up a conversation unload from the DOM. If you enumerate images
and get fewer than you generated, scroll up to force them back in:

```
computer screenshot                                  (required before coordinate scrolls)
computer scroll direction=up scroll_amount=10        (10 is the per-call max)
```

Repeat, then re-run the enumeration snippet. Re-check the BLOB/CDN type after
reloading — it can differ from what it was on first render.

## Tool limits worth knowing

| Limit | Value |
|-------|-------|
| `computer` wait `duration` | max 10 seconds |
| `computer` scroll `scroll_amount` | max 10 |
| `computer` `zoom` region crop | not supported in this pane — returns the full screenshot |
| JS eval return size | large returns are spilled to a file and you get the path |
| JS eval context | persists between calls — wrap in an IIFE and stash state on `window` |
