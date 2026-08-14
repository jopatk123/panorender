"""图像校验:文件可读性与 2:1 宽高比。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, UnidentifiedImageError

# 等距柱状全景图目标宽高比(宽/高)
ASPECT_RATIO_TARGET = 2.0
# 容差:±1%,应对重采样舍入
ASPECT_TOLERANCE = 0.01

# 支持的输入图片扩展名
SUPPORTED_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png"})


class ValidationError(Exception):
    """图像校验失败。"""


def validate_image(path: Path) -> tuple[int, int]:
    """校验单张图片,返回 (width, height)。

    校验项:
      1. 文件存在且可读
      2. 图像未损坏(PIL verify)
      3. 宽高比为 2:1(±1% 容差)

    校验失败抛出 ValidationError。
    """
    if not path.is_file():
        raise ValidationError(f"文件不存在: {path}")

    try:
        with Image.open(path) as img:
            img.verify()  # 仅校验完整性,verify 后需重新打开读取尺寸
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError(f"图像损坏或格式不支持: {exc}") from exc

    try:
        with Image.open(path) as img:
            width, height = img.size
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError(f"无法读取图像尺寸: {exc}") from exc

    if height == 0:
        raise ValidationError(f"图像高度为 0: {width}x{height}")

    ratio = width / height
    if abs(ratio - ASPECT_RATIO_TARGET) > ASPECT_TOLERANCE:
        raise ValidationError(f"宽高比不为 2:1(实际 {width}x{height},比值 {ratio:.3f})")

    return width, height


def scan_panoramas(input_dir: Path) -> list[Path]:
    """扫描输入目录,返回支持的全景图文件列表(按文件名排序)。"""
    if not input_dir.is_dir():
        raise ValidationError(f"输入目录不存在: {input_dir}")

    files = [
        p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return sorted(files, key=lambda p: p.name)
