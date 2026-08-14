"""渲染核心逻辑测试(不调用 ffmpeg)。"""

from __future__ import annotations

from pathlib import Path

from panorender.models import RenderConfig
from panorender.renderer import build_concat_args, build_frame_args, yaw_for_frame


def test_yaw_mapping_full_circle() -> None:
    # 4 帧:物理角度 0,120,240,360 → yaw 0,120,-120,0
    n = 4
    assert yaw_for_frame(0, n) == 0.0
    assert yaw_for_frame(1, n) == 120.0
    assert yaw_for_frame(2, n) == -120.0
    assert yaw_for_frame(3, n) == 0.0


def test_yaw_first_equals_last() -> None:
    """首末帧 yaw 相等,保证无缝循环。"""
    n = 900
    assert yaw_for_frame(0, n) == yaw_for_frame(n - 1, n) == 0.0


def test_yaw_single_frame() -> None:
    assert yaw_for_frame(0, 1) == 0.0


def test_yaw_range_within_bounds() -> None:
    """所有帧 yaw 必须落在 v360 的 -180~180 范围内。"""
    n = 900
    for i in range(n):
        yaw = yaw_for_frame(i, n)
        assert -180.0 <= yaw <= 180.0


def test_build_frame_args(tmp_path: Path) -> None:
    config = RenderConfig(duration=1, fps=10)
    image = tmp_path / "img.jpg"
    output = tmp_path / "frame_000000.png"
    args = build_frame_args(image, output, config, 45.0)
    joined = " ".join(args)
    assert args[0] == "ffmpeg"
    assert "v360=input=e:output=flat" in joined
    assert "yaw=45.0" in joined
    assert "h_fov=85.0" in joined
    assert str(image) in args
    assert str(output) in args


def test_build_frame_args_negative_yaw(tmp_path: Path) -> None:
    """负数 yaw 应正确出现在命令参数中。"""
    config = RenderConfig(duration=1, fps=10)
    args = build_frame_args(tmp_path / "img.jpg", tmp_path / "f.png", config, -90.0)
    joined = " ".join(args)
    assert "yaw=-90.0" in joined


def test_build_concat_args(tmp_path: Path) -> None:
    config = RenderConfig()
    pattern = str(tmp_path / "frame_%06d.png")
    output = tmp_path / "out.mp4"
    args = build_concat_args(pattern, output, config)
    assert args[0] == "ffmpeg"
    assert "libx264" in args
    assert "yuv420p" in args
    assert "-framerate" in args
    assert str(config.fps) in args
    assert str(config.total_frames) in args
    assert pattern in args
    assert str(output) in args
