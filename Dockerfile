FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TREASURE_HOST=0.0.0.0 \
    TREASURE_PORT=8000

WORKDIR /app
COPY main.py requirements.txt ./
COPY src ./src
COPY web ./web

RUN addgroup --system app && adduser --system --ingroup app app \
    && chown -R app:app /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=2).read()" || exit 1

CMD ["python", "main.py", "--host", "0.0.0.0", "--port", "8000"]
