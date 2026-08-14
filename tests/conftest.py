"""测试 fixtures:用 Pillow 合成图片,不依赖外部媒体文件。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def input_dir(tmp_path: Path) -> Path:
    """输入目录:含合法 2:1、比例错误、损坏三类图片。"""
    directory = tmp_path / "input"
    directory.mkdir()
    Image.new("RGB", (400, 200), (100, 150, 200)).save(directory / "good.jpg", "JPEG")
    Image.new("RGB", (300, 200), (200, 100, 50)).save(directory / "bad_ratio.jpg", "JPEG")
    (directory / "broken.jpg").write_bytes(b"not a real jpeg content")
    return directory


@pytest.fixture
def valid_panorama(tmp_path: Path) -> Path:
    """单张合法 2:1 全景图。"""
    path = tmp_path / "pano.jpg"
    Image.new("RGB", (400, 200), (10, 20, 30)).save(path, "JPEG")
    return path
