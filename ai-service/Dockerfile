FROM python:3.12-slim AS runtime

WORKDIR /app

ARG APP_UID=1000
ARG APP_GID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NLTK_DATA=/usr/share/nltk_data

COPY requirements.txt .
# torch chỉ được kéo gián tiếp qua docling (ingestion) và không dùng GPU.
# Cài bản CPU trước để pip không tải wheel CUDA (~2.5GB).
RUN pip install --upgrade pip \
    && pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r requirements.txt

# query_transformer.py gọi nltk.download() ở cấp module, tức là chạy mỗi lần
# container khởi động. Tải sẵn vào image để không phụ thuộc mạng lúc start.
RUN python -m nltk.downloader -d "$NLTK_DATA" punkt punkt_tab

RUN groupadd --gid "$APP_GID" app \
    && useradd --uid "$APP_UID" --gid app --create-home app

COPY --chown=app:app . .

USER app

EXPOSE 8000

# start-period dài vì import openai/langchain/qdrant + load BM25 index (~15MB)
# mất khá lâu; backend và frontend đều chờ service này healthy mới khởi động.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read()" || exit 1

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
