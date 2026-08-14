"""批量处理逻辑测试(mock ffmpeg,不实际渲染)。"""

from __future__ import annotations

import json
from pathlib import Path

from panorender.batch import BatchProcessor
from panorender.models import RenderConfig, TaskStatus
from panorender.renderer import RenderError
from panorender.reporter import Reporter


def _patch_ffmpeg(monkeypatch) -> None:
    """跳过 ffmpeg 可用性检查。"""
    monkeypatch.setattr("panorender.batch.check_ffmpeg", lambda: None)


def test_process_flow(input_dir: Path, tmp_path: Path, monkeypatch) -> None:
    """合法图成功,比例错误与损坏图跳过(需求 5.2)。"""
    output_dir = tmp_path / "output"
    config = RenderConfig(duration=1, fps=10, retries=0)
    reporter = Reporter(output_dir)
    processor = BatchProcessor(input_dir, output_dir, config, reporter)

    def fake_render(image, output, cfg, cmd_file):  # noqa: ANN001
        output.write_bytes(b"fake mp4")

    monkeypatch.setattr("panorender.batch.render", fake_render)
    _patch_ffmpeg(monkeypatch)

    processor.run()
    by_name = {r.source.name: r for r in reporter.results}
    assert by_name["good.jpg"].status == TaskStatus.SUCCESS
    # 校验失败(比例不符/损坏)计入"跳过"项,但携带错误信息
    assert by_name["bad_ratio.jpg"].status == TaskStatus.SKIPPED
    assert by_name["bad_ratio.jpg"].error is not None
    assert by_name["broken.jpg"].status == TaskStatus.SKIPPED
    assert by_name["broken.jpg"].error is not None


def test_resume_skips_existing(input_dir: Path, tmp_path: Path, monkeypatch) -> None:
    """已存在的输出文件应被跳过,不调用 render。"""
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    (output_dir / "good.mp4").write_bytes(b"existing")

    config = RenderConfig(duration=1, fps=10, retries=0)
    reporter = Reporter(output_dir)
    processor = BatchProcessor(input_dir, output_dir, config, reporter)

    def assert_not_called(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("render 不应被调用")

    monkeypatch.setattr("panorender.batch.render", assert_not_called)
    _patch_ffmpeg(monkeypatch)

    processor.run()
    by_name = {r.source.name: r for r in reporter.results}
    assert by_name["good.jpg"].status == TaskStatus.SKIPPED


def test_retry_until_success(input_dir: Path, tmp_path: Path, monkeypatch) -> None:
    """前两次失败、第三次成功,retries=2 应最终成功。"""
    output_dir = tmp_path / "output"
    config = RenderConfig(duration=1, fps=10, retries=2)
    reporter = Reporter(output_dir)
    processor = BatchProcessor(input_dir, output_dir, config, reporter)

    attempts = {"n": 0}

    def flaky_render(image, output, cfg, cmd_file):  # noqa: ANN001
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RenderError("transient")
        output.write_bytes(b"ok")

    monkeypatch.setattr("panorender.batch.render", flaky_render)
    _patch_ffmpeg(monkeypatch)

    processor.run()
    by_name = {r.source.name: r for r in reporter.results}
    assert by_name["good.jpg"].status == TaskStatus.SUCCESS


def test_report_generated(input_dir: Path, tmp_path: Path, monkeypatch) -> None:
    """处理完成后报告应包含全部任务。"""
    output_dir = tmp_path / "output"
    config = RenderConfig(duration=1, fps=10, retries=0)
    reporter = Reporter(output_dir)
    processor = BatchProcessor(input_dir, output_dir, config, reporter)

    monkeypatch.setattr(
        "panorender.batch.render",
        lambda image, output, cfg, cmd: output.write_bytes(b"x"),
    )
    _patch_ffmpeg(monkeypatch)

    processor.run()
    report = reporter.write_report(10.0)
    assert report.exists()
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["summary"]["total"] == 3
    assert report.with_suffix(".md").exists()
