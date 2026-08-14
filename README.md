# Panorender

批量将等距柱状全景图(Equirectangular Projection)转换为第一人称水平旋转视频。

输入单张 2:1 等距柱状全景图,输出 yaw 从 0° 匀速水平旋转至 360° 的普通透视视角视频,支持无缝循环。渲染引擎基于 FFmpeg 的 `v360` + `sendcmd` 滤镜,提供命令行批量处理与 PySide6 桌面 GUI。

## 特性

- **纯 FFmpeg 渲染**:`v360` 投影转换 + `sendcmd` 逐帧动态 yaw,无重度图形依赖
- **批量处理**:扫描目录自动处理全部全景图
- **断点续跑**:已成功输出的文件跳过,中断后可继续
- **错误恢复**:损坏/宽高比不符的图片跳过并记录,失败任务自动重试
- **图像校验**:文件可读性、2:1 宽高比校验
- **运行报告**:成功/跳过/失败条目与耗时统计
- **桌面 GUI**:PySide6(Qt6)图形界面,可视化操作

## 环境要求

- Python ≥ 3.10
- FFmpeg ≥ 5.0(需含 `v360` 与 `sendcmd` 滤镜,推荐 6.0+)
- macOS / Linux / Windows

## 安装

```bash
# 克隆仓库
git clone https://github.com/jopatk123/panorender.git
cd panorender

# 安装核心依赖(命令行批量处理)
uv sync

# 如需桌面 GUI,额外安装可选依赖
uv sync --extra gui

# 或使用 pip
pip install -e .          # 仅核心
pip install -e ".[gui]"   # 含 GUI
```

确认 FFmpeg 已安装且包含所需滤镜:

```bash
ffmpeg -version
ffmpeg -h filter=v360    # 应输出 v360 滤镜说明
ffmpeg -filters | grep sendcmd
```

## 使用

### 命令行

```bash
# 基本用法:处理输入目录下所有全景图,输出到输出目录
panorender -i ./input -o ./output

# 指定参数
panorender -i ./input -o ./output --duration 30 --fps 30 --width 1920 --height 1080 --fov 85

# 限制并行任务数与重试次数
panorender -i ./input -o ./output --workers 2 --retries 3
```

### GUI

```bash
panorender-gui
```

在界面中选择输入/输出目录、调整参数后点击开始即可批量处理,实时查看进度与日志。

## 参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| 输出分辨率 | 1920×1080 | 视频宽高 |
| 帧率 | 30 fps | 输出帧率 |
| 时长 | 30 s | 单视频时长 |
| 水平 FOV | 85° | 贴近人眼视角 |
| yaw 范围 | 0° ~ 360° | 水平旋转一周 |
| 并行数 | 1 | 同时渲染的任务数 |
| 重试次数 | 3 | 单张失败后的重试次数 |

## 技术要点

- `v360` 的 `yaw` 参数范围为 -180°~180°,程序将物理角度 0°~360° 映射为该范围(≤180° 取正值,>180° 取 `角度-360°`)
- `sendcmd` 命令时间使用与帧 PTS 一致的高精度浮点,避免命令时间精度不足导致个别帧 yaw 未更新
- 首末帧 yaw 均为 0°,支持视频无缝循环

## 开发

```bash
# 运行测试
uv run pytest

# 代码检查与格式化
uv run ruff check .
uv run ruff format .

# 类型检查
uv run mypy
```

## 许可证

MIT
