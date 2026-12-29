FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --system --uid 10001 --user-group --no-create-home app \
 && mkdir -p /srv/documentos /srv/ocr && chown 10001:10001 /srv/documentos /srv/ocr
WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY alembic.ini .
COPY migrations migrations
COPY app app
USER 10001:10001
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]

FROM runtime AS test
USER root
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY pyproject.toml .
COPY tests tests
USER 10001:10001
CMD ["pytest"]

# OCR en español, sin red: solo descifra, extrae el texto y lo devuelve por una carpeta compartida.
FROM runtime AS ocr
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends ocrmypdf tesseract-ocr-spa \
 && rm -rf /var/lib/apt/lists/*
USER 10001:10001
CMD ["python", "-m", "app.documentos.ocr"]
