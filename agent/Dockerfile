FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PORT=8080

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/agent/

WORKDIR /app
CMD exec uvicorn agent.main:app --host 0.0.0.0 --port ${PORT}
