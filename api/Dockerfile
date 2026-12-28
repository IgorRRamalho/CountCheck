FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATABASE=/data/countcheck.sqlite
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data
COPY __init__.py main.py detector.py ./api/
COPY models ./api/models
USER 10001
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
