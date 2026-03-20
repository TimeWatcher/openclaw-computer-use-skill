from pathlib import Path

import numpy as np
from PIL import Image

from computer_use.vision import ClawbotVisionClient


def test_write_temp_image_compresses_large_images(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    pixels = rng.integers(0, 255, size=(1600, 2400, 3), dtype=np.uint8)
    image = Image.fromarray(pixels, mode="RGB")

    client = ClawbotVisionClient()
    path, metadata = client.write_temp_image(image, purpose="aggressive", prompt="Describe the UI layout.")
    try:
        assert path.exists()
        assert metadata["purpose"] == "aggressive"
        assert max(metadata["prepared_dimensions"]) <= 1200
        assert metadata["prepared_size_bytes"] < metadata["baseline_png_size_bytes"]
    finally:
        path.unlink(missing_ok=True)


def test_write_temp_image_uses_text_profile_for_ocr_like_prompts() -> None:
    image = Image.new("RGB", (2200, 1400), color="white")

    client = ClawbotVisionClient()
    path, metadata = client.write_temp_image(
        image,
        purpose="auto",
        prompt="Extract the error text exactly from this screenshot.",
    )
    try:
        assert path.exists()
        assert metadata["purpose"] == "text"
        assert metadata["max_edge"] == 1800
    finally:
        path.unlink(missing_ok=True)
