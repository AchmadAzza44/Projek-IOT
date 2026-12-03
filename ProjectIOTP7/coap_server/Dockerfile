FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir aiocoap

COPY coap_server.py .

EXPOSE 5683/udp

CMD ["python3", "coap_server.py"]
