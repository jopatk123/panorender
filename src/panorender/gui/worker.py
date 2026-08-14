"""GUI 后台渲染工作线程。"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from ..batch import BatchProcessor
from ..models import RenderConfig
from ..reporter import Reporter


class RenderWorker(QObject):
    """在子线程中运行批量处理,通过信号通知主线程。"""

    progress = Signal(int, int, str)  # done, total, name
    logged = Signal(str)  # 日志行
    finished = Signal(float, str)  # elapsed, report_path
    failed = Signal(str)  # 错误信息

    def __init__(self, input_dir: Path, output_dir: Path, config: RenderConfig) -> None:
        super().__init__()
        self._input_dir = input_dir
        self._output_dir = output_dir
        self._config = config
        self._processor: BatchProcessor | None = None

    @Slot()
    def run(self) -> None:
        """执行批量处理(在子线程调用)。"""
        reporter = Reporter(self._output_dir, self.logged.emit)
        self._processor = BatchProcessor(
            self._input_dir,
            self._output_dir,
            self._config,
            reporter,
            lambda done, total, name: self.progress.emit(done, total, name),
        )
        start = time.monotonic()
        try:
            self._processor.run()
        except Exception as exc:  # noqa: BLE001 子线程兜底
            self.failed.emit(str(exc))
            return
        elapsed = time.monotonic() - start
        report_path = reporter.write_report(elapsed)
        self.finished.emit(elapsed, str(report_path))

    def cancel(self) -> None:
        """请求取消。"""
        if self._processor is not None:
            self._processor.cancel()
