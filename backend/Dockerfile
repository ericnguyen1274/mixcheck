FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    NUMBA_CACHE_DIR=/srv/cache/numba \
    HF_HOME=/data/models
WORKDIR /srv

# FFmpeg validates and decodes uploads; libsndfile is used by SoundFile.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Pinned dependencies first, so code changes reuse this layer.
COPY requirements.lock .
RUN pip install -r requirements.lock

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app

# A new named volume copies the ownership of this directory.
RUN useradd --create-home --uid 10001 mixcheck \
    && mkdir -p /data/storage \
    && mkdir -p /srv/cache/numba /data/models /data/dictionaries \
    && chown -R mixcheck /data/storage /data/models /data/dictionaries /srv/cache
USER mixcheck

# Compile numba functions now, so the first analysis is not slowed by it.
RUN python -m app.analyzers.warmup

EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
