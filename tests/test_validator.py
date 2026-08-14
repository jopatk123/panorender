"""图像校验测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from panorender.validator import ValidationError, scan_panoramas, validate_image


def test_validate_valid(valid_panorama: Path) -> None:
    assert validate_image(valid_panorama) == (400, 200)


def test_validate_bad_ratio(tmp_path: Path) -> None:
    path = tmp_path / "bad.jpg"
    Image.new("RGB", (300, 200)).save(path, "JPEG")
    with pytest.raises(ValidationError, match="宽高比"):
        validate_image(path)


def test_validate_corrupted(tmp_path: Path) -> None:
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"garbage data")
    with pytest.raises(ValidationError, match="损坏"):
        validate_image(path)


def test_validate_not_exist(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="不存在"):
        validate_image(tmp_path / "nope.jpg")


def test_scan_panoramas(input_dir: Path) -> None:
    files = scan_panoramas(input_dir)
    names = [f.name for f in files]
    assert "good.jpg" in names
    assert "bad_ratio.jpg" in names
    assert "broken.jpg" in names
    assert names == sorted(names)


def test_scan_supports_png(tmp_path: Path) -> None:
    Image.new("RGB", (200, 100)).save(tmp_path / "pano.png", "PNG")
    files = scan_panoramas(tmp_path)
    assert len(files) == 1
    assert files[0].suffix == ".png"


def test_scan_ignores_unsupported(tmp_path: Path) -> None:
    (tmp_path / "note.txt").write_text("hello")
    Image.new("RGB", (200, 100)).save(tmp_path / "pano.jpg", "JPEG")
    files = scan_panoramas(tmp_path)
    assert len(files) == 1
