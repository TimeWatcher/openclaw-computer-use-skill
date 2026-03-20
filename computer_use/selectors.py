from __future__ import annotations

from pathlib import Path

from .models import Rect, ResolvedTarget, SelectorSpec
from .screen import ScreenCapture
from .vision import ClawbotVisionClient, match_template
from .windows import WindowManager


class TargetResolver:
    def __init__(
        self,
        screen_capture: ScreenCapture | None = None,
        window_manager: WindowManager | None = None,
        vision_client: ClawbotVisionClient | None = None,
    ) -> None:
        self.screen_capture = screen_capture or ScreenCapture()
        self.window_manager = window_manager or WindowManager()
        self.vision_client = vision_client or ClawbotVisionClient()

    def resolve(self, selector: SelectorSpec, allow_clawbot: bool = False) -> ResolvedTarget:
        window = self.window_manager.find_window(selector)

        if any([selector.automation_id, selector.name, selector.text, selector.control_type, selector.class_name]):
            control = self.window_manager.find_control(selector, window=window)
            if control is not None:
                rect = self.window_manager.get_rect(control)
                point = self._offset_point(rect.center, selector.offset)
                return ResolvedTarget(
                    rect=rect,
                    point=point,
                    source="uia",
                    confidence=1.0,
                    metadata={"name": self.window_manager._control_name(control)},
                )

        if selector.image_path:
            target = self._resolve_image_template(selector=selector, window_rect=self.window_manager.get_rect(window) if window else None)
            if target is not None:
                return target

        if selector.relative_xy and window is not None:
            rect = self.window_manager.get_rect(window)
            x = rect.left + int(rect.width * selector.relative_xy[0])
            y = rect.top + int(rect.height * selector.relative_xy[1])
            point = self._offset_point((x, y), selector.offset)
            exact_rect = Rect.from_xywh(point[0], point[1], 1, 1)
            return ResolvedTarget(rect=exact_rect, point=point, source="relative-window", confidence=0.6)

        if allow_clawbot and selector.text:
            target = self._resolve_with_clawbot(selector=selector, window_rect=self.window_manager.get_rect(window) if window else None)
            if target is not None:
                return target

        if selector.exact_coords:
            point = self._offset_point(selector.exact_coords, selector.offset)
            rect = Rect.from_xywh(point[0], point[1], 1, 1)
            return ResolvedTarget(rect=rect, point=point, source="exact-coords", confidence=0.4)

        raise LookupError(f"Could not resolve selector: {selector}")

    def _resolve_image_template(self, selector: SelectorSpec, window_rect: Rect | None) -> ResolvedTarget | None:
        template_path = Path(selector.image_path)
        if not template_path.is_absolute():
            template_path = Path(__file__).resolve().parents[1] / template_path

        search_rect = self._search_rect(selector=selector, window_rect=window_rect)
        image = self.screen_capture.capture_array(region=search_rect)
        match = match_template(image, template_path, threshold=selector.confidence)
        if match is None:
            return None

        local_rect, score = match
        absolute_rect = local_rect.translate(search_rect.left, search_rect.top)
        point = self._offset_point(absolute_rect.center, selector.offset)
        return ResolvedTarget(
            rect=absolute_rect,
            point=point,
            source="image-template",
            confidence=score,
            metadata={"template": str(template_path)},
        )

    def _resolve_with_clawbot(self, selector: SelectorSpec, window_rect: Rect | None) -> ResolvedTarget | None:
        search_rect = self._search_rect(selector=selector, window_rect=window_rect)
        image = self.screen_capture.capture(region=search_rect)
        temp_path, image_prep = self.vision_client.write_temp_image(
            image,
            purpose="text",
            prompt=selector.text or selector.name or "target UI element",
        )
        try:
            result = self.vision_client.locate_target(
                image_path=temp_path,
                target_description=selector.text or selector.name or "target UI element",
                image_size=(image.width, image.height),
                image_prep_metadata=image_prep,
            )
            if result.get("status") != "success":
                return None
            payload = result.get("payload", {})
            if not payload.get("found"):
                return None
            bbox = payload.get("bbox")
            if not isinstance(bbox, list) or len(bbox) != 4:
                return None
            rect = Rect(left=int(bbox[0]), top=int(bbox[1]), right=int(bbox[2]), bottom=int(bbox[3]))
            absolute_rect = rect.translate(search_rect.left, search_rect.top)
            point = self._offset_point(absolute_rect.center, selector.offset)
            confidence = float(payload.get("confidence", 0.5))
            return ResolvedTarget(
                rect=absolute_rect,
                point=point,
                source="clawbot-vision",
                confidence=confidence,
                metadata={
                    "reason": payload.get("reason", ""),
                    "image_prep": result.get("image_prep"),
                },
            )
        finally:
            temp_path.unlink(missing_ok=True)

    def _search_rect(self, selector: SelectorSpec, window_rect: Rect | None) -> Rect:
        if selector.region is not None:
            return Rect.from_xywh(*selector.region)
        if window_rect is not None:
            return window_rect
        return self.screen_capture.primary_monitor().rect

    @staticmethod
    def _offset_point(point: tuple[int, int], offset: tuple[int, int]) -> tuple[int, int]:
        return (point[0] + offset[0], point[1] + offset[1])
