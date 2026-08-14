"""批量处理编排:扫描、校验、断点续跑、重试、并行。"""

from __future__ import annotations

import tempfile
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from .models import RenderConfig, TaskResult, TaskStatus
from .renderer import RenderError, build_command_file, check_ffmpeg, render
from .reporter import Reporter
from .validator import ValidationError, scan_panoramas, validate_image

ProgressCallback = Callable[[int, int, str], None]


class BatchProcessor:
    """批量处理全景图:校验 → 断点续跑 → 渲染(带重试),支持并行与取消。"""

    def __init__(
        self,
        input_dir: Path,
        output_dir: Path,
        config: RenderConfig,
        reporter: Reporter,
        progress_callback: ProgressCallback | None = None,
    ) -> None:
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.config = config
        self.reporter = reporter
        self.progress_callback = progress_callback
        self._cancelled = False

    def cancel(self) -> None:
        """请求取消(协作式,当前任务完成后停止)。"""
        self._cancelled = True

    @property
    def cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:
        """执行批量处理。"""
        check_ffmpeg()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        files = scan_panoramas(self.input_dir)
        total = len(files)
        if total == 0:
            return

        # 命令文件只生成一次(同一 config 下完全相同)
        with tempfile.TemporaryDirectory() as tmp:
            cmd_file = build_command_file(self.config, Path(tmp))
            completed = 0
            with ThreadPoolExecutor(max_workers=self.config.workers) as pool:
                futures: list[Future[TaskResult]] = []
                for path in files:
                    if self._cancelled:
                        break
                    futures.append(pool.submit(self._process_one, path, cmd_file))

                for fut in futures:
                    result = fut.result()
                    self.reporter.log(result)
                    completed += 1
                    if self.progress_callback:
                        self.progress_callback(completed, total, result.source.name)

    def _process_one(self, image: Path, cmd_file: Path) -> TaskResult:
        """处理单张图片:校验 → 断点续跑 → 渲染(带重试)。"""
        start = time.monotonic()
        output = self.output_dir / f"{image.stem}.mp4"

        # 断点续跑:已存在且非空则跳过
        if output.exists() and output.stat().st_size > 0:
            return TaskResult(
                source=image,
                status=TaskStatus.SKIPPED,
                output=output,
                elapsed=time.monotonic() - start,
            )

        # 图像校验:校验失败(比例不符/损坏)计入"跳过"项(需求 5.2)
        try:
            validate_image(image)
        except ValidationError as exc:
            return TaskResult(
                source=image,
                status=TaskStatus.SKIPPED,
                elapsed=time.monotonic() - start,
                error=str(exc),
            )

        # 渲染(带重试)
        last_error = ""
        for _ in range(self.config.retries + 1):
            if self._cancelled:
                return TaskResult(
                    source=image,
                    status=TaskStatus.FAILED,
                    elapsed=time.monotonic() - start,
                    error="已取消",
                )
            try:
                render(image, output, self.config, cmd_file)
                return TaskResult(
                    source=image,
                    status=TaskStatus.SUCCESS,
                    output=output,
                    elapsed=time.monotonic() - start,
                )
            except RenderError as exc:
                last_error = str(exc)

        return TaskResult(
            source=image,
            status=TaskStatus.FAILED,
            elapsed=time.monotonic() - start,
            error=last_error,
        )
