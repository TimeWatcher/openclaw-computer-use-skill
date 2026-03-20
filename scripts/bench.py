from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from computer_use import ComputerUseController, SelectorSpec, VerificationPlan


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run benchmark scenarios for the computer-use skill.")
    parser.add_argument("scenario", choices=["doctor", "notepad"])
    return parser.parse_args()


def run_doctor() -> dict:
    controller = ComputerUseController()
    active = controller.windows.get_active_window()
    return {
        "success": True,
        "active_window": controller.windows._control_name(active) if active is not None else None,
        "monitors": [monitor.rect.to_xywh() for monitor in controller.screen.list_monitors()],
    }


def run_notepad() -> dict:
    controller = ComputerUseController()
    top = _launch_notepad_window(controller)
    title = top.window_text()
    selector = SelectorSpec(
        window_handle=top.handle,
        window_title=title,
        control_type="Document",
        class_name="RichEditD2DPT",
        prefer_active_window=False,
    )
    payload = "computer-use benchmark"
    result = controller.type_into(
        selector=selector,
        text=payload,
        human=False,
        paste=True,
        verification=None,
        retries=3,
    )
    if result.success:
        controller.hotkey("ctrl", "a")
        copy_result = controller.hotkey("ctrl", "c", verification=VerificationPlan(expected_clipboard=payload))
        result.success = copy_result.success
        result.verification["clipboard"] = copy_result.verification.get("clipboard")
        result.errors.extend(copy_result.errors)

    screenshot = Path.cwd() / ".artifacts" / "bench-notepad.png"
    controller.observe(path=screenshot)
    return {
        "success": result.success,
        "message": result.message,
        "attempts": result.attempts,
        "verification": result.verification,
        "errors": result.errors,
        "screenshot": str(screenshot),
        "window_title": title,
    }


def _launch_notepad_window(controller: ComputerUseController):
    before_handles = {window.handle for window in controller.windows.list_windows() if getattr(window, "handle", None)}
    subprocess.Popen(["notepad.exe"])
    deadline = time.time() + 12.0

    while time.time() < deadline:
        for window in controller.windows.list_windows():
            handle = getattr(window, "handle", None)
            title = window.window_text()
            if not title:
                continue
            if "notepad" not in title.casefold() and "记事本" not in title.casefold():
                continue
            if handle not in before_handles:
                try:
                    window.set_focus()
                except Exception:
                    pass
                return window
        time.sleep(0.25)

    for window in controller.windows.list_windows():
        title = window.window_text()
        if title and ("notepad" in title.casefold() or "记事本" in title.casefold()):
            try:
                window.set_focus()
            except Exception:
                pass
            return window

    raise RuntimeError("No Notepad window could be discovered.")


def main() -> int:
    args = parse_args()
    payload = run_doctor() if args.scenario == "doctor" else run_notepad()
    print(json.dumps(payload, indent=2))
    return 0 if payload.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
