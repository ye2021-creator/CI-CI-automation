FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Copy ML training module if it exists (copied by build script)
# This will be available when built via scripts/build-and-deploy-quality-gate.sh
# Note: Docker COPY doesn't support conditional logic, so the build script must copy it
COPY ml_training /app/ml_training

# Create models directory
RUN mkdir -p /app/models

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
