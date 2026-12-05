FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY Code/BACKEND/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY Code/BACKEND ./backend
COPY Code/FRONTEND ./FRONTEND

RUN useradd --system --uid 10001 --create-home campuspulse \
    && chown -R campuspulse:campuspulse /app

WORKDIR /app/backend
USER campuspulse

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "--error-logfile", "-", "wsgi:app"]
