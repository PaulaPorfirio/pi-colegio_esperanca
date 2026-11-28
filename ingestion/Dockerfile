FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Usuário sem privilégios; /state guarda cursor e heartbeat (volume persistente)
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /state /data/sample \
    && chown -R app:app /state /data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
USER app

CMD ["python", "-m", "src.collector"]
