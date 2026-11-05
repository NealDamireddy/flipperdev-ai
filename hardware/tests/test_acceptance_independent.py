"""Independent offline acceptance tests for the hardware verification harness."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw


def assert_counter_png(path: Path, expected_count: int) -> None:
    """Check the counter's graphical state using only the screenshot pixels."""
    if type(expected_count) is not int or not 0 <= expected_count <= 8:
        raise ValueError("The expected counter value must be an integer from 0 to 8")

    with Image.open(path, formats=["PNG"]) as image:
        pixels = image.convert("RGB")
    assert pixels.size == (128, 64), "The counter viewport must be 128×64"
    foreground = pixels.getpixel((4, 35))
    background = pixels.getpixel((14, 40))
    assert foreground != background, "The first cell must contrast with the gap"

    for index in range(8):
        left = 4 + 15 * index
        assert pixels.getpixel((left, 35)) == foreground, f"Missing cell {index} border"
        expected = foreground if index < expected_count else background
        center = pixels.getpixel((left + 5, 40))
        assert center == expected, f"Cell {index} center has the wrong state"


def write_counter_fixture(path: Path, active_cells: set[int]) -> None:
    image = Image.new("1", (128, 64), 1)
    draw = ImageDraw.Draw(image)
    for index in range(8):
        left = 4 + 15 * index
        fill = 0 if index in active_cells else 1
        draw.rectangle((left, 35, left + 9, 44), fill=fill, outline=0)
    image.save(path, format="PNG")


@pytest.mark.parametrize("expected_count", [0, 1, 2, 8])
def test_counter_png_oracle_accepts_expected_prefix(tmp_path, expected_count):
    screenshot = tmp_path / "screen.png"
    write_counter_fixture(screenshot, set(range(expected_count)))

    assert_counter_png(screenshot, expected_count)


def test_counter_png_oracle_rejects_scrambled_cells_with_same_count(tmp_path):
    screenshot = tmp_path / "screen.png"
    write_counter_fixture(screenshot, {0, 2})

    with pytest.raises(AssertionError, match="Cell 1 center"):
        assert_counter_png(screenshot, 2)


def test_counter_png_oracle_rejects_blank_or_stale_screenshot(tmp_path):
    screenshot = tmp_path / "screen.png"
    Image.new("1", (128, 64), 1).save(screenshot)
    with pytest.raises(AssertionError, match="contrast"):
        assert_counter_png(screenshot, 0)

    write_counter_fixture(screenshot, {0})
    with pytest.raises(AssertionError, match="Cell 1 center"):
        assert_counter_png(screenshot, 2)
