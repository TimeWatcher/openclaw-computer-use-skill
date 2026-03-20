import numpy as np
from pathlib import Path

from PIL import Image, ImageDraw

from computer_use.vision import match_template


def test_match_template(tmp_path: Path) -> None:
    haystack = Image.new("RGB", (120, 120), color="white")
    draw = ImageDraw.Draw(haystack)
    draw.rectangle((40, 50, 69, 79), fill="black")
    draw.rectangle((48, 58, 61, 71), fill="white")

    needle = Image.new("RGB", (30, 30), color="black")
    needle_draw = ImageDraw.Draw(needle)
    needle_draw.rectangle((8, 8, 21, 21), fill="white")
    needle_path = tmp_path / "needle.png"
    needle.save(needle_path)

    match = match_template(haystack_rgb=np.array(haystack), needle_path=needle_path, threshold=0.8)
    assert match is not None
    rect, score = match
    assert rect.left == 40
    assert rect.top == 50
    assert score >= 0.8
