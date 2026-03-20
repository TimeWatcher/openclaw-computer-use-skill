from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @classmethod
    def from_xywh(cls, left: int, top: int, width: int, height: int) -> "Rect":
        return cls(left=left, top=top, right=left + width, bottom=top + height)

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    @property
    def center(self) -> tuple[int, int]:
        return (self.left + self.width // 2, self.top + self.height // 2)

    def to_xywh(self) -> tuple[int, int, int, int]:
        return (self.left, self.top, self.width, self.height)

    def expand(self, padding: int) -> "Rect":
        return Rect(
            left=self.left - padding,
            top=self.top - padding,
            right=self.right + padding,
            bottom=self.bottom + padding,
        )

    def translate(self, dx: int, dy: int) -> "Rect":
        return Rect(
            left=self.left + dx,
            top=self.top + dy,
            right=self.right + dx,
            bottom=self.bottom + dy,
        )


@dataclass(frozen=True)
class MonitorInfo:
    index: int
    rect: Rect
    is_primary: bool = False


@dataclass
class SelectorSpec:
    backend: str = "uia"
    window_handle: int | None = None
    window_title: str | None = None
    window_title_regex: str | None = None
    automation_id: str | None = None
    name: str | None = None
    text: str | None = None
    control_type: str | None = None
    class_name: str | None = None
    image_path: str | Path | None = None
    region: tuple[int, int, int, int] | None = None
    relative_xy: tuple[float, float] | None = None
    exact_coords: tuple[int, int] | None = None
    offset: tuple[int, int] = (0, 0)
    confidence: float = 0.85
    allow_fuzzy: bool = True
    index: int = 0
    timeout: float = 6.0
    require_visible: bool = True
    require_enabled: bool = True
    prefer_active_window: bool = True


@dataclass
class VerificationPlan:
    expected_window_title: str | None = None
    expected_focus_name: str | None = None
    expected_clipboard: str | None = None
    require_state_change: bool = False
    timeout: float = 3.0
    post_delay: float = 0.25


@dataclass
class ResolvedTarget:
    rect: Rect
    point: tuple[int, int]
    source: str
    confidence: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ActionResult:
    success: bool
    message: str
    attempts: int = 1
    target: ResolvedTarget | None = None
    verification: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
