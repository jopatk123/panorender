FROM python:3.12-slim

# 安装 ffmpeg(渲染依赖)
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# 仅复制构建所需文件(利用 Docker 层缓存)
COPY pyproject.toml ./
COPY src ./src

# 安装运行时依赖(不含开发依赖)
RUN uv sync --no-dev

ENTRYPOINT ["uv", "run", "panorender"]
