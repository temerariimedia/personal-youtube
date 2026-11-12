FROM python:3.11-slim

WORKDIR /app

# Install system dependencies including FFmpeg
RUN apt-get update && apt-get install -y \
    gcc \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy service code
COPY . .

# Generate proto code
RUN python -m grpc_tools.protoc \
    -I proto \
    --python_out=proto/generated \
    --grpc_python_out=proto/generated \
    proto/*.proto

# Expose gRPC port
EXPOSE 50052

# Run service
CMD ["python", "main.py"]
