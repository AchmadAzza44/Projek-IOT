FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends protobuf-compiler \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY telemetry.proto gateway_service.py ./
RUN protoc --python_out=. telemetry.proto

RUN mkdir -p /app/data

CMD ["python", "-u", "gateway_service.py"]