"""GUI 主窗口。"""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QThread, QUrl
from PySide6.QtGui import QCloseEvent, QDesktopServices
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..models import RenderConfig
from ..validator import ValidationError, scan_panoramas
from .worker import RenderWorker

# 日志状态对应的颜色
_LOG_COLORS = {"success": "#2e7d32", "skipped": "#757575", "failed": "#c62828"}


class MainWindow(QMainWindow):
    """主窗口:目录选择、参数配置、进度与日志显示。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Panorender — 全景图旋转视频批量生成")
        self.resize(760, 620)
        self._thread: QThread | None = None
        self._worker: RenderWorker | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        """构建界面。"""
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # 目录选择区
        dir_box = QGroupBox("目录")
        dir_layout = QGridLayout(dir_box)
        dir_layout.addWidget(QLabel("输入目录:"), 0, 0)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("选择全景图所在目录")
        dir_layout.addWidget(self.input_edit, 0, 1)
        btn_in = QPushButton("浏览")
        btn_in.clicked.connect(self._choose_input)
        dir_layout.addWidget(btn_in, 0, 2)

        self.input_count_label = QLabel("未选择")
        dir_layout.addWidget(self.input_count_label, 1, 1)

        dir_layout.addWidget(QLabel("输出目录:"), 2, 0)
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("选择视频输出目录")
        dir_layout.addWidget(self.output_edit, 2, 1)
        btn_out = QPushButton("浏览")
        btn_out.clicked.connect(self._choose_output)
        dir_layout.addWidget(btn_out, 2, 2)
        root.addWidget(dir_box)

        # 参数区
        param_box = QGroupBox("参数")
        param_layout = QGridLayout(param_box)
        self.duration_spin = self._make_double(1, 600, 30.0, " s")
        self.fps_spin = self._make_int(1, 120, 30)
        self.width_spin = self._make_int(16, 7680, 1920)
        self.height_spin = self._make_int(16, 4320, 1080)
        self.fov_spin = self._make_double(1, 179, 85.0, " °")
        self.workers_spin = self._make_int(1, 32, 1)
        self.retries_spin = self._make_int(0, 10, 3)
        params = [
            ("时长", self.duration_spin),
            ("帧率", self.fps_spin),
            ("宽度", self.width_spin),
            ("高度", self.height_spin),
            ("水平FOV", self.fov_spin),
            ("并行数", self.workers_spin),
            ("重试次数", self.retries_spin),
        ]
        for i, (label, widget) in enumerate(params):
            row, col = divmod(i, 4)
            param_layout.addWidget(QLabel(label), row, col * 2)
            param_layout.addWidget(widget, row, col * 2 + 1)
        root.addWidget(param_box)

        # 操作区
        op_row = QHBoxLayout()
        self.start_btn = QPushButton("开始")
        self.start_btn.clicked.connect(self._start)
        self.stop_btn = QPushButton("停止")
        self.stop_btn.clicked.connect(self._stop)
        self.stop_btn.setEnabled(False)
        op_row.addWidget(self.start_btn)
        op_row.addWidget(self.stop_btn)
        op_row.addStretch()
        self.status_label = QLabel("就绪")
        op_row.addWidget(self.status_label)
        root.addLayout(op_row)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setFormat("%p%")
        root.addWidget(self.progress_bar)

        # 日志区
        log_box = QGroupBox("日志")
        log_layout = QVBoxLayout(log_box)
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        log_layout.addWidget(self.log_edit)
        root.addWidget(log_box, 1)

    @staticmethod
    def _make_int(minv: int, maxv: int, default: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minv, maxv)
        spin.setValue(default)
        return spin

    @staticmethod
    def _make_double(minv: float, maxv: float, default: float, suffix: str) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minv, maxv)
        spin.setValue(default)
        spin.setSuffix(suffix)
        spin.setDecimals(1)
        return spin

    def _choose_input(self) -> None:
        """选择输入目录并显示识别到的图片数量。"""
        directory = QFileDialog.getExistingDirectory(self, "选择输入目录")
        if directory:
            self.input_edit.setText(directory)
            try:
                files = scan_panoramas(Path(directory))
                self.input_count_label.setText(f"识别到 {len(files)} 张全景图")
            except ValidationError:
                self.input_count_label.setText("目录无效")

    def _choose_output(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if directory:
            self.output_edit.setText(directory)

    def _start(self) -> None:
        """启动批量处理。"""
        input_dir = self.input_edit.text().strip()
        output_dir = self.output_edit.text().strip()
        if not input_dir or not output_dir:
            QMessageBox.warning(self, "提示", "请先选择输入与输出目录")
            return
        try:
            config = RenderConfig(
                duration=self.duration_spin.value(),
                fps=self.fps_spin.value(),
                width=self.width_spin.value(),
                height=self.height_spin.value(),
                fov=self.fov_spin.value(),
                workers=self.workers_spin.value(),
                retries=self.retries_spin.value(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "参数错误", str(exc))
            return

        self._set_running(True)
        self.progress_bar.setValue(0)
        self.log_edit.clear()
        self._append_plain(f"开始处理: {input_dir}")

        self._thread = QThread()
        self._worker = RenderWorker(Path(input_dir), Path(output_dir), config)
        self._worker.moveToThread(self._thread)
        self._worker.progress.connect(self._on_progress)
        self._worker.logged.connect(self._on_logged)
        self._worker.finished.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._thread.started.connect(self._worker.run)
        self._thread.start()

    def _stop(self) -> None:
        """请求停止(协作式)。"""
        if self._worker is not None:
            self._worker.cancel()
            self._append_plain("正在停止(当前任务完成后停止)…")

    def _on_progress(self, done: int, total: int, name: str) -> None:
        pct = int(done / total * 100) if total else 0
        self.progress_bar.setValue(pct)
        self.status_label.setText(f"{done}/{total}  {name}")

    def _on_logged(self, line: str) -> None:
        """日志着色显示:按状态字段上色。"""
        parts = line.split("|")
        color = "black"
        if len(parts) >= 2:
            color = _LOG_COLORS.get(parts[1].strip(), "black")
        self.log_edit.append(f'<span style="color:{color}">{html.escape(line)}</span>')

    def _on_finished(self, elapsed: float, report: str) -> None:
        self._append_plain(f"完成,耗时 {elapsed:.1f}s,报告: {report}")
        self.status_label.setText("完成")
        self._set_running(False)
        ret = QMessageBox.information(
            self,
            "完成",
            f"批量处理完成,耗时 {elapsed:.1f}s。\n是否打开输出目录?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ret == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(report).parent)))

    def _on_failed(self, msg: str) -> None:
        self._append_plain(f"错误: {msg}")
        self.status_label.setText("出错")
        self._set_running(False)
        QMessageBox.critical(self, "错误", msg)

    def _append_plain(self, line: str) -> None:
        self.log_edit.append(html.escape(line))

    def _set_running(self, running: bool) -> None:
        """切换运行/停止状态下的控件可用性。"""
        self.start_btn.setEnabled(not running)
        self.stop_btn.setEnabled(running)
        widgets = (
            self.input_edit,
            self.output_edit,
            self.duration_spin,
            self.fps_spin,
            self.width_spin,
            self.height_spin,
            self.fov_spin,
            self.workers_spin,
            self.retries_spin,
        )
        for widget in widgets:
            widget.setEnabled(not running)

    def closeEvent(self, event: QCloseEvent) -> None:
        """关闭窗口时确保后台线程退出。"""
        if self._thread is not None and self._thread.isRunning():
            if self._worker is not None:
                self._worker.cancel()
            self._thread.quit()
            self._thread.wait(3000)
        event.accept()
