"""日志记录与运行报告生成。"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import cast

from .models import TaskResult, TaskStatus

LogCallback = Callable[[str], None]


class Reporter:
    """记录处理日志并生成运行报告(JSON + Markdown)。"""

    def __init__(self, output_dir: Path, log_callback: LogCallback | None = None) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = output_dir / "panorender.log"
        self.log_callback = log_callback
        self.results: list[TaskResult] = []

    def log(self, result: TaskResult) -> None:
        """记录单条结果到日志文件并触发回调。"""
        self.results.append(result)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] {result.source.name} | {result.status.value} | {result.elapsed:.2f}s"
        if result.error:
            line += f" | {result.error}"
        with self.log_file.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        if self.log_callback:
            self.log_callback(line)

    def write_report(self, total_elapsed: float) -> Path:
        """生成 JSON + Markdown 报告,返回 JSON 文件路径。"""
        counter = Counter(r.status for r in self.results)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        details = [
            {
                "file": r.source.name,
                "status": r.status.value,
                "output": str(r.output) if r.output else None,
                "elapsed": round(r.elapsed, 3),
                "error": r.error,
            }
            for r in self.results
        ]
        report = {
            "generated_at": datetime.now().isoformat(),
            "total_elapsed": round(total_elapsed, 3),
            "summary": {
                "total": len(self.results),
                "success": counter[TaskStatus.SUCCESS],
                "skipped": counter[TaskStatus.SKIPPED],
                "failed": counter[TaskStatus.FAILED],
            },
            "details": details,
        }
        json_path = self.output_dir / f"report_{ts}.json"
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        self._write_markdown(report, ts)
        return json_path

    def _write_markdown(self, report: dict[str, object], ts: str) -> None:
        """生成 Markdown 可读摘要。"""
        summary = cast(dict[str, int], report["summary"])
        lines = [
            "# Panorender 运行报告",
            "",
            f"- 生成时间: {report['generated_at']}",
            f"- 总耗时: {report['total_elapsed']}s",
            f"- 总数: {summary['total']}",
            f"- 成功: {summary['success']}",
            f"- 跳过: {summary['skipped']}",
            f"- 失败: {summary['failed']}",
            "",
            "## 明细",
            "",
            "| 文件 | 状态 | 耗时(s) | 说明 |",
            "| --- | --- | --- | --- |",
        ]
        details = cast(list[dict[str, object]], report["details"])
        for detail in details:
            note = detail["error"] or ""
            lines.append(
                f"| {detail['file']} | {detail['status']} | {detail['elapsed']} | {note} |"
            )
        md_path = self.output_dir / f"report_{ts}.md"
        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
