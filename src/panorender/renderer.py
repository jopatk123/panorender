"""FFmpeg 渲染核心:v360 投影转换 + sendcmd 逐帧 yaw。"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .models import RenderConfig


class RenderError(Exception):
    """渲染失败。"""


def yaw_for_frame(frame_index: int, total_frames: int) -> float:
    """计算第 frame_index 帧的 v360 yaw 值。

    物理角度 0°~360° 映射到 v360 范围 -180°~180°:
      - 物理角度 ≤ 180°: yaw = 物理角度(正值)
      - 物理角度 > 180°:  yaw = 物理角度 - 360(负值)

    末帧 yaw=360° → 映射为 0°,与首帧一致,实现无缝循环。
    """
    if total_frames <= 1:
        return 0.0
    phys = frame_index * 360.0 / (total_frames - 1)
    return phys if phys <= 180.0 else phys - 360.0


def build_command_file(config: RenderConfig, dest_dir: Path) -> Path:
    """生成 sendcmd 命令文件。

    每行格式:`<高精度时间> all yaw <高精度值>;`
    时间与 yaw 值均用 repr 输出,保证与帧 PTS(双精度)精确匹配,
    避免因精度不足导致个别帧 yaw 未更新。
    """
    lines: list[str] = []
    for i in range(config.total_frames):
        timestamp = i / config.fps
        yaw = yaw_for_frame(i, config.total_frames)
        lines.append(f"{timestamp!r} all yaw {yaw!r};")
    dest_dir.mkdir(parents=True, exist_ok=True)
    cmd_path = dest_dir / "v360_cmd.txt"
    cmd_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cmd_path


def build_ffmpeg_args(image: Path, output: Path, cmd_file: Path, config: RenderConfig) -> list[str]:
    """构造 ffmpeg 命令参数。"""
    vf = (
        f"sendcmd=filename={cmd_file},"
        f"v360=input=e:output=flat:w={config.width}:h={config.height}"
        f":h_fov={config.fov}"
    )
    return [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-framerate",
        str(config.fps),
        "-i",
        str(image),
        "-vf",
        vf,
        "-frames:v",
        str(config.total_frames),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-bf",
        "0",
        str(output),
    ]


def check_ffmpeg() -> None:
    """检查 ffmpeg 可用性及 v360/sendcmd 滤镜,缺失抛 RenderError。"""
    if shutil.which("ffmpeg") is None:
        raise RenderError("未找到 ffmpeg,请先安装并加入 PATH")
    for name in ("v360", "sendcmd"):
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-h", f"filter={name}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RenderError(f"ffmpeg 缺少滤镜: {name}")


def render(image: Path, output: Path, config: RenderConfig, cmd_file: Path) -> None:
    """执行单张图片的渲染,失败抛出 RenderError。"""
    args = build_ffmpeg_args(image, output, cmd_file, config)
    try:
        result = subprocess.run(args, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise RenderError(f"启动 ffmpeg 失败: {exc}") from exc
    if result.returncode != 0:
        tail = "\n".join(result.stderr.splitlines()[-15:])
        raise RenderError(f"ffmpeg 退出码 {result.returncode}\n{tail}")
