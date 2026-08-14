"""FFmpeg 渲染核心:逐帧 v360 投影转换 + 视频拼接。

采用逐帧渲染方案:对每一帧用独立的 ffmpeg 命令渲染(v360 指定 yaw),
然后用 ffmpeg 将所有帧拼接为视频。此方案确保每帧 yaw 值精确设置,
避免 sendcmd + v360 process_command 在 FFmpeg 8.x 中的已知问题
(第 3 帧及以后 yaw 不生效)。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .models import RenderConfig

# 单任务内帧级并行度上限
_MAX_FRAME_WORKERS = 8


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


def build_frame_args(
    image: Path, output: Path, config: RenderConfig, yaw: float
) -> list[str]:
    """构造单帧渲染的 ffmpeg 命令参数。"""
    return [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(image),
        "-vf",
        f"v360=input=e:output=flat:w={config.width}:h={config.height}"
        f":h_fov={config.fov}:yaw={yaw!r}",
        "-frames:v",
        "1",
        str(output),
    ]


def build_concat_args(
    frames_pattern: str, output: Path, config: RenderConfig
) -> list[str]:
    """构造帧序列拼接为视频的 ffmpeg 命令参数。"""
    return [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-framerate",
        str(config.fps),
        "-i",
        frames_pattern,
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
    """检查 ffmpeg 可用性及 v360 滤镜,缺失抛 RenderError。"""
    if shutil.which("ffmpeg") is None:
        raise RenderError("未找到 ffmpeg,请先安装并加入 PATH")
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-h", "filter=v360"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RenderError("ffmpeg 缺少滤镜: v360")


def _run_ffmpeg(args: list[str]) -> None:
    """执行 ffmpeg 命令,失败抛出 RenderError。"""
    try:
        result = subprocess.run(args, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise RenderError(f"启动 ffmpeg 失败: {exc}") from exc
    if result.returncode != 0:
        tail = "\n".join(result.stderr.splitlines()[-15:])
        raise RenderError(f"ffmpeg 退出码 {result.returncode}\n{tail}")


ProgressFrameCallback = Callable[[int, int], None]


def render(
    image: Path,
    output: Path,
    config: RenderConfig,
    progress_callback: ProgressFrameCallback | None = None,
) -> None:
    """逐帧渲染并拼接为视频。

    对每一帧用独立的 ffmpeg 命令渲染(v360 指定 yaw),输出为 PNG 临时文件,
    然后用 ffmpeg 拼接为 H.264 视频。帧级并行加速渲染。

    Args:
        image: 输入全景图路径
        output: 输出视频路径
        config: 渲染配置
        progress_callback: 可选的帧进度回调 (completed_frames, total_frames)
    """
    total = config.total_frames
    workers = min(os.cpu_count() or 4, _MAX_FRAME_WORKERS, total)

    with tempfile.TemporaryDirectory() as tmp:
        frames_dir = Path(tmp) / "frames"
        frames_dir.mkdir()

        def render_one(frame_index: int) -> None:
            yaw = yaw_for_frame(frame_index, total)
            frame_path = frames_dir / f"frame_{frame_index:06d}.png"
            _run_ffmpeg(build_frame_args(image, frame_path, config, yaw))

        # 并行渲染所有帧
        completed = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for _ in pool.map(render_one, range(total)):
                completed += 1
                if progress_callback:
                    progress_callback(completed, total)

        # 拼接成视频
        pattern = str(frames_dir / "frame_%06d.png")
        _run_ffmpeg(build_concat_args(pattern, output, config))
