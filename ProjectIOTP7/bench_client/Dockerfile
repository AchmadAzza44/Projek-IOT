FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for tc netem
RUN apt-get update && apt-get install -y \
    iproute2 \
    iputils-ping \
    net-tools \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip install --no-cache-dir \
    aiocoap \
    paho-mqtt \
    httpx \
    matplotlib \
    pandas \
    numpy

# Copy all Python scripts
COPY coap_client_demo.py .
COPY benchmark_protocols.py .
COPY plot_results.py .

CMD ["bash"]
