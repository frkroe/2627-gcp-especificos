# Built by `gcloud run jobs deploy ride-simulator --source=simulator` (Lab 1B).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py stations.csv ./

CMD ["python", "main.py"]
