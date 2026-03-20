# Complex Vision and Clawbot

Use Clawbot image analysis when:

- the UI tree is incomplete or misleading
- the app is highly visual
- OCR or template matching alone cannot disambiguate the target
- you need a grounded description of what changed on screen

## What Clawbot is good for

- identifying the likely target in a cluttered screenshot
- reading labels or status text exactly
- telling you which step the UI is waiting for
- narrowing the region for the next local action

## What Clawbot should not do alone

- drive blind repeated clicks
- bypass verification
- replace a stable UIA selector when one exists

## Prompt pattern

Use narrow prompts tied to visible evidence. Prefer:

```text
Identify the primary action button in this screenshot. Quote its visible label exactly. If you can localize it, return approximate JSON bbox coordinates and mark uncertainty clearly.
```

If Clawbot returns an approximate bounding box, treat it as a hint. Re-check the post-action state after any click.

## Compression behavior

The computer-use skill preprocesses screenshots before sending them to Clawbot:

- `text` profile: larger max edge, higher JPEG quality, preserve UI text better
- `balanced` profile: default for general screenshots
- `aggressive` profile: stronger compression for coarse visual understanding

The skill chooses between optimized PNG and 4:4:4 JPEG based on which one saves more bytes while keeping the screenshot readable.

Even with compression, the biggest savings come from sending a small relevant region instead of the whole display.
