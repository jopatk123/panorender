"""命令行入口。"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

from .batch import BatchProcessor
from .models import RenderConfig, TaskStatus
from .reporter import Reporter


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="panorender",
        description="批量将等距柱状全景图转换为第一人称水平旋转视频",
    )
    parser.add_argument("-i", "--input", required=True, type=Path, help="输入图片目录")
    parser.add_argument("-o", "--output", required=True, type=Path, help="输出视频目录")
    parser.add_argument("--duration", type=float, default=30.0, help="视频时长(秒),默认 30")
    parser.add_argument("--fps", type=int, default=30, help="帧率,默认 30")
    parser.add_argument("--width", type=int, default=1920, help="输出宽度,默认 1920")
    parser.add_argument("--height", type=int, default=1080, help="输出高度,默认 1080")
    parser.add_argument("--fov", type=float, default=85.0, help="水平 FOV(度),默认 85")
    parser.add_argument("--workers", type=int, default=1, help="并行任务数,默认 1")
    parser.add_argument("--retries", type=int, default=3, help="失败重试次数,默认 3")
    return parser


def main(argv: list[str] | None = None) -> int:
    """命令行入口,返回退出码:0=全部成功,2=存在失败,1=参数错误。"""
    parser = build_parser()
    args = parser.parse_args(argv)

    input_dir = args.input.resolve()
    output_dir = args.output.resolve()

    if not input_dir.is_dir():
        print(f"错误:输入目录不存在: {input_dir}", file=sys.stderr)
        return 1

    try:
        config = RenderConfig(
            duration=args.duration,
            fps=args.fps,
            width=args.width,
            height=args.height,
            fov=args.fov,
            workers=args.workers,
            retries=args.retries,
        )
    except ValueError as exc:
        print(f"错误:参数无效: {exc}", file=sys.stderr)
        return 1

    reporter = Reporter(output_dir)

    def progress(done: int, total: int, name: str) -> None:
        print(f"[{done}/{total}] {name}")

    processor = BatchProcessor(input_dir, output_dir, config, reporter, progress)

    start = time.monotonic()
    try:
        processor.run()
    except Exception as exc:  # noqa: BLE001 顶层兜底
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    elapsed = time.monotonic() - start

    report_path = reporter.write_report(elapsed)
    counter = Counter(r.status for r in reporter.results)
    print(
        f"\n完成:成功 {counter[TaskStatus.SUCCESS]} / "
        f"跳过 {counter[TaskStatus.SKIPPED]} / "
        f"失败 {counter[TaskStatus.FAILED]},耗时 {elapsed:.1f}s"
    )
    print(f"报告: {report_path}")
    return 0 if counter[TaskStatus.FAILED] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
