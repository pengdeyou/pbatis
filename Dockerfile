# Dockerfile for pybatis-plus
# 多阶段构建：builder 装 Cython 编译扩展，runtime 镜像小

# ---- Stage 1: builder ----
FROM python:3.13-slim AS builder

WORKDIR /build

# 安装构建依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc g++ libc6-dev \
    && rm -rf /var/lib/apt/lists/*

# 装 pybatis-plus + 驱动
COPY pyproject.toml setup.py ./
COPY lib/ ./lib/
COPY README.rst CHANGELOG.md LICENSE AUTHORS ./

# Cython 加速（不跳过）
RUN pip install --no-cache-dir cython \
    && pip install --no-cache-dir ".[postgresql,mysql,asyncio]"

# ---- Stage 2: runtime ----
FROM python:3.13-slim

WORKDIR /app

# 复制 builder 装好的包（避免运行时重装）
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# 复制项目（如果需要源码）
# COPY --from=builder /build/lib /app/lib

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import pybatis; print('pybatis', pybatis.__version__)" || exit 1

# 入口点（用户可覆盖）
CMD ["python", "-c", "import pybatis; print('pybatis-plus', pybatis.__version__)"]

# 元数据
LABEL org.opencontainers.image.title="pybatis-plus"
LABEL org.opencontainers.image.description="Python 数据库工具与对象关系映射（ORM）框架"
LABEL org.opencontainers.image.source="https://gitee.com/pybatis/pybatis-plus"
LABEL org.opencontainers.image.licenses="MIT"
