from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .models import Rect

TEXT_HEAVY_HINTS = (
    "text",
    "ocr",
    "quote",
    "exact",
    "label",
    "button",
    "menu",
    "title",
    "error",
    "read",
    "search",
    "extract",
    "field",
    "status",
)

COMPRESSION_PROFILES = {
    "text": {"max_edge": 1800, "jpeg_quality": 88, "sharpen": True},
    "balanced": {"max_edge": 1440, "jpeg_quality": 78, "sharpen": True},
    "aggressive": {"max_edge": 1200, "jpeg_quality": 68, "sharpen": False},
}


def match_template(haystack_rgb: np.ndarray, needle_path: str | Path, threshold: float = 0.85) -> tuple[Rect, float] | None:
    needle = cv2.imread(str(needle_path), cv2.IMREAD_COLOR)
    if needle is None:
        raise FileNotFoundError(f"Template image not found: {needle_path}")

    haystack_bgr = cv2.cvtColor(haystack_rgb, cv2.COLOR_RGB2BGR)
    height, width = needle.shape[:2]

    if float(np.std(needle)) < 1e-6:
        result = cv2.matchTemplate(haystack_bgr, needle, cv2.TM_SQDIFF_NORMED)
        min_score, _, min_loc, _ = cv2.minMaxLoc(result)
        confidence = 1.0 - float(min_score)
        if confidence < threshold:
            return None
        rect = Rect.from_xywh(min_loc[0], min_loc[1], width, height)
        return rect, confidence

    result = cv2.matchTemplate(haystack_bgr, needle, cv2.TM_CCOEFF_NORMED)
    _, max_score, _, max_loc = cv2.minMaxLoc(result)
    if max_score < threshold:
        return None

    rect = Rect.from_xywh(max_loc[0], max_loc[1], width, height)
    return rect, float(max_score)


class ClawbotVisionClient:
    def __init__(self, python_exe: str | Path | None = None, script_path: str | Path | None = None) -> None:
        self.python_exe = str(python_exe or sys.executable)
        self.script_path = Path(script_path or self._default_script_path())

    def available(self) -> bool:
        return self.script_path.exists()

    def analyze(
        self,
        image_path: str | Path,
        prompt: str,
        max_tokens: int = 1000,
        image_prep_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self.available():
            return {"status": "error", "message": f"Vision analyzer not found: {self.script_path}"}

        command = [
            self.python_exe,
            str(self.script_path),
            str(image_path),
            prompt,
            "--max-tokens",
            str(max_tokens),
        ]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        if completed.returncode != 0 and not completed.stdout.strip():
            return {"status": "error", "message": completed.stderr.strip() or "Vision analyzer failed."}

        try:
            result = json.loads(completed.stdout)
        except json.JSONDecodeError:
            return {"status": "error", "message": "Vision analyzer returned non-JSON output.", "raw": completed.stdout}

        if image_prep_metadata:
            result["image_prep"] = image_prep_metadata
        return result

    def locate_target(
        self,
        image_path: str | Path,
        target_description: str,
        image_size: tuple[int, int],
        image_prep_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        width, height = image_size
        prompt = (
            "Find the UI target described below in the screenshot. "
            "Return JSON only with keys found, bbox, confidence, and reason. "
            f"Screenshot size is width={width}, height={height}. "
            "bbox must be [left, top, right, bottom] in screenshot pixel coordinates. "
            "If uncertain, set found to false.\n\n"
            f"Target: {target_description}"
        )
        result = self.analyze(
            image_path=image_path,
            prompt=prompt,
            image_prep_metadata=image_prep_metadata,
        )
        if result.get("status") != "success":
            return result

        analysis = result.get("analysis", "")
        try:
            payload = json.loads(analysis)
        except json.JSONDecodeError:
            payload = self._extract_json_object(analysis)
        if payload is None:
            return {"status": "error", "message": "Could not parse JSON bbox from Clawbot response.", "raw": analysis}
        return {
            "status": "success",
            "payload": payload,
            "raw": analysis,
            "image_prep": image_prep_metadata or result.get("image_prep"),
        }

    def write_temp_image(
        self,
        image: Image.Image,
        purpose: str = "auto",
        prompt: str | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        prepared_bytes, mime_type, metadata = self._prepare_image_bytes(image=image, purpose=purpose, prompt=prompt)
        suffix = ".jpg" if mime_type == "image/jpeg" else ".png"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            handle.write(prepared_bytes)
            path = Path(handle.name)
        metadata["temp_path"] = str(path)
        return path, metadata

    def _prepare_image_bytes(
        self,
        image: Image.Image,
        purpose: str = "auto",
        prompt: str | None = None,
    ) -> tuple[bytes, str, dict[str, Any]]:
        normalized = ImageOps.exif_transpose(image)
        resolved_purpose = self._resolve_purpose(purpose=purpose, prompt=prompt)
        profile = COMPRESSION_PROFILES[resolved_purpose]

        original_size = normalized.size
        baseline_png = self._encode_png(normalized)
        working = normalized.copy()

        if max(working.size) > profile["max_edge"]:
            scale = profile["max_edge"] / max(working.size)
            resized_size = (
                max(1, int(round(working.width * scale))),
                max(1, int(round(working.height * scale))),
            )
            working = working.resize(resized_size, Image.Resampling.LANCZOS)
            if profile["sharpen"]:
                working = working.filter(ImageFilter.UnsharpMask(radius=1.2, percent=140, threshold=2))

        png_bytes = self._encode_png(working)
        jpeg_bytes = self._encode_jpeg(self._flatten_to_rgb(working), quality=profile["jpeg_quality"])

        if len(jpeg_bytes) <= int(len(png_bytes) * 0.96):
            chosen_bytes = jpeg_bytes
            mime_type = "image/jpeg"
        else:
            chosen_bytes = png_bytes
            mime_type = "image/png"

        metadata = {
            "purpose": resolved_purpose,
            "original_dimensions": [original_size[0], original_size[1]],
            "prepared_dimensions": [working.width, working.height],
            "baseline_png_size_bytes": len(baseline_png),
            "prepared_size_bytes": len(chosen_bytes),
            "mime_type": mime_type,
            "jpeg_quality": profile["jpeg_quality"],
            "max_edge": profile["max_edge"],
            "sharpened_after_resize": bool(profile["sharpen"] and working.size != original_size),
            "compression_ratio_vs_png": round(len(chosen_bytes) / max(1, len(baseline_png)), 4),
        }
        return chosen_bytes, mime_type, metadata

    def _resolve_purpose(self, purpose: str, prompt: str | None) -> str:
        normalized = purpose.strip().casefold() if purpose else "auto"
        if normalized in COMPRESSION_PROFILES:
            return normalized
        if normalized != "auto":
            return "balanced"

        prompt_text = (prompt or "").casefold()
        if any(hint in prompt_text for hint in TEXT_HEAVY_HINTS):
            return "text"
        return "balanced"

    @staticmethod
    def _encode_png(image: Image.Image) -> bytes:
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        return buffer.getvalue()

    @staticmethod
    def _encode_jpeg(image: Image.Image, quality: int) -> bytes:
        buffer = io.BytesIO()
        image.save(
            buffer,
            format="JPEG",
            quality=quality,
            optimize=True,
            progressive=True,
            subsampling=0,
        )
        return buffer.getvalue()

    @staticmethod
    def _flatten_to_rgb(image: Image.Image) -> Image.Image:
        if image.mode == "RGB":
            return image
        if image.mode == "L":
            return image.convert("RGB")
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background

    @staticmethod
    def _extract_json_object(text: str) -> dict[str, Any] | None:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None

    @staticmethod
    def _default_script_path() -> Path:
        return Path(__file__).resolve().parents[2] / "vision-analyzer" / "vision_analyzer.py"
