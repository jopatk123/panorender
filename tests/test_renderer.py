"""渲染核心逻辑测试(不调用 ffmpeg)。"""

from __future__ import annotations

from pathlib import Path

from panorender.models import RenderConfig
from panorender.renderer import build_command_file, build_ffmpeg_args, yaw_for_frame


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


def test_build_command_file(tmp_path: Path) -> None:
    config = RenderConfig(duration=1, fps=10)
    cmd = build_command_file(config, tmp_path)
    lines = [line for line in cmd.read_text().strip().split("\n") if line]
    assert len(lines) == 10
    assert "all yaw" in lines[0]
    assert lines[0].endswith(";")
    assert "yaw 0.0" in lines[0]
    assert "yaw 0.0" in lines[-1]


def test_build_command_file_uses_high_precision(tmp_path: Path) -> None:
    """命令时间须为高精度浮点,匹配帧 PTS。"""
    config = RenderConfig(duration=1, fps=3)  # PTS: 0, 1/3, 2/3
    cmd = build_command_file(config, tmp_path)
    content = cmd.read_text()
    assert "0.3333333333333333" in content


def test_build_ffmpeg_args(tmp_path: Path) -> None:
    config = RenderConfig()
    image = tmp_path / "img.jpg"
    output = tmp_path / "out.mp4"
    cmd = tmp_path / "cmd.txt"
    args = build_ffmpeg_args(image, output, cmd, config)
    joined = " ".join(args)
    assert args[0] == "ffmpeg"
    assert "v360=input=e:output=flat" in joined
    assert "h_fov=85.0" in joined
    assert "libx264" in args
    assert "yuv420p" in args
    assert "-frames:v" in args
    assert str(config.total_frames) in args
    assert str(image) in args
    assert str(output) in args
