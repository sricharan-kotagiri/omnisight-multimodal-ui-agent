from PIL import Image

from ai_self_healing.image_crop import crop_bounds, crop_image
from ai_self_healing.vlm.parse import Region


def test_crop_bounds_clamp_padding_to_the_image():
    region = Region(x=0, y=0, width=10, height=10)
    assert crop_bounds(200, 100, region, padding=24) == (0, 0, 34, 34)


def test_crop_bounds_stop_at_the_far_edge():
    region = Region(x=180, y=80, width=50, height=40)
    assert crop_bounds(200, 100, region, padding=24) == (156, 56, 200, 100)


def test_crop_image_writes_the_clamped_box(tmp_path):
    source = tmp_path / "full.png"
    Image.new("RGB", (200, 100), "white").save(source)
    dest = tmp_path / "crop.png"
    bounds = crop_image(source, dest, Region(x=0, y=0, width=10, height=10))
    with Image.open(dest) as cropped:
        assert cropped.size == (bounds[2] - bounds[0], bounds[3] - bounds[1])
        assert cropped.size == (34, 34)
