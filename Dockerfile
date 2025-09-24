FROM python:3.12-slim

# minimal system deps
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# app code
COPY app.py .

# where the SQLite DB will live (bind a volume here)
ENV POMO_DATA_DIR=/data
RUN mkdir -p /data

EXPOSE 80
CMD ["python", "app.py"]
