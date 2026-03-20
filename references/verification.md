# Verification

## Default checks

- Window title contains the expected app name.
- Focus moved to the expected control name when typing is about to happen.
- Clipboard matches the expected string after copy operations.
- Visible state changed after clicks that should open menus, dialogs, or toggles.
- Paste mode is preferred for deterministic multilingual text entry when IME state may affect raw keystrokes.

## Retry policy

1. Re-focus the target window.
2. Re-resolve the selector.
3. Nudge the click point by a few pixels around center.
4. Stop after bounded retries and inspect again.

## Evidence

- Save screenshots for failures in `.artifacts/`.
- Record which resolver source succeeded: `uia`, `image-template`, `relative-window`, `clawbot-vision`, or `exact-coords`.
- Keep the verification message attached to the result object.
