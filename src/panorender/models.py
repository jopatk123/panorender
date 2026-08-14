"""数据模型:渲染配置与任务结果。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class TaskStatus(str, Enum):
    """单张图片的处理状态。"""

    SUCCESS = "success"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class RenderConfig:
    """渲染参数(不可变,便于安全共享)。"""

    duration: float = 30.0  # 视频时长(秒)
    fps: int = 30  # 帧率
    width: int = 1920  # 输出宽度
    height: int = 1080  # 输出高度
    fov: float = 85.0  # 水平 FOV(度)
    workers: int = 1  # 并行任务数
    retries: int = 3  # 失败重试次数

    def __post_init__(self) -> None:
        if self.duration <= 0:
            raise ValueError("时长必须大于 0")
        if self.fps <= 0:
            raise ValueError("帧率必须大于 0")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("分辨率必须大于 0")
        if not 0 < self.fov < 360:
            raise ValueError("FOV 必须在 (0, 360) 范围内")
        if self.workers < 1:
            raise ValueError("并行数至少为 1")
        if self.retries < 0:
            raise ValueError("重试次数不能为负")

    @property
    def total_frames(self) -> int:
        """输出总帧数。"""
        return int(self.duration * self.fps)


@dataclass
class TaskResult:
    """单张图片的处理结果。"""

    source: Path
    status: TaskStatus = TaskStatus.FAILED
    output: Path | None = None
    elapsed: float = 0.0
    error: str | None = None

    @property
    def succeeded(self) -> bool:
        return self.status == TaskStatus.SUCCESS
