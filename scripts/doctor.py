from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from computer_use import ComputerUseController


def main() -> int:
    controller = ComputerUseController()
    capture_path = Path.cwd() / ".artifacts" / "doctor-capture.png"
    controller.observe(path=capture_path)

    active = controller.windows.get_active_window()
    active_title = controller.windows._control_name(active) if active is not None else None
    monitors = [
        {
            "index": monitor.index,
            "rect": monitor.rect.to_xywh(),
            "is_primary": monitor.is_primary,
        }
        for monitor in controller.screen.list_monitors()
    ]

    payload = {
        "python": sys.version,
        "vision_analyzer_available": controller.vision.available(),
        "active_window": active_title,
        "monitors": monitors,
        "capture_path": str(capture_path),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
