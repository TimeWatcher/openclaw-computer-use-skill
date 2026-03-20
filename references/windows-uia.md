# Windows UI Automation

## Choose the backend deliberately

- Use `uia` first for modern desktop apps, WinUI, and most Electron apps with accessibility enabled.
- Use `win32` if a legacy app exposes a weak UIA tree but still has stable Win32 handles.
- Do not assume browser content is fully exposed through accessibility APIs. Browser chrome often is; page content may not be.

## Selector order

1. `window_handle`
2. `automation_id`
3. `name` plus `control_type`
4. `class_name`
5. `image_path`
6. `relative_xy`
7. `exact_coords`

## Discovery loop

1. Activate the target window.
2. Dump the UI tree with `scripts/inspect_ui.py`.
3. Build the narrowest selector that is still stable.
4. Verify focus or visible state after action.

## Caveats

- DPI scaling can make raw coordinate automation brittle.
- Virtualized lists may not expose every row until scrolled into view.
- Some secure fields and elevated apps block synthetic input.
- Electron accessibility may need to be enabled for good UIA results.

