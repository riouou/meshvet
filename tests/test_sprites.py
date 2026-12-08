from PIL import Image

from meshvet.sprites import validate_flipbook


def _rules(report: dict) -> set[str]:
    return {i["rule"] for i in report["issues"]}


def test_clean_sheet(tmp_path):
    path = tmp_path / "clean.png"
    Image.new("RGBA", (512, 512), (0, 0, 0, 0)).save(path)
    assert validate_flipbook(str(path), rows=4, cols=4)["issue_count"] == 0


def test_oversized_sheet(tmp_path):
    path = tmp_path / "big.png"
    Image.new("RGBA", (2048, 2048), (0, 0, 0, 0)).save(path)
    assert "max_dimensions" in _rules(validate_flipbook(str(path), rows=4, cols=4))


def test_misaligned_sheet(tmp_path):
    path = tmp_path / "odd.png"
    Image.new("RGBA", (510, 510), (0, 0, 0, 0)).save(path)
    assert {"grid_alignment", "power_of_two"} <= _rules(validate_flipbook(str(path), rows=4, cols=4))


def test_frame_edge_bleed(tmp_path):
    path = tmp_path / "bleed.png"
    img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    img.putpixel((128, 50), (255, 255, 255, 255))  # left edge of frame 1
    img.save(path)
    report = validate_flipbook(str(path), rows=4, cols=4)
    assert _rules(report) == {"frame_edge_bleed"}
    assert "[1]" in report["issues"][0]["detail"]
