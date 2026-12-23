FROM python:3.12-slim

WORKDIR /app

# Install minimal system dependencies for audio/psycopg/onnxruntime
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --retries 10 --default-timeout 120 -r requirements.txt

# Pre-download the lightweight ONNX embedding model (~33MB) during build
# so container startup and RAG queries work fast with zero runtime downloads.
RUN python -c "from fastembed import TextEmbedding; list(TextEmbedding('BAAI/bge-small-en-v1.5').embed(['warmup']))"

COPY backend/app ./app
COPY backend/tests ./tests
COPY docs ./docs

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
