FROM python:3.12-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch CPU-only first in its own layer.
# Using the PyTorch CDN (not PyPI) gives a smaller (~200 MB) CPU-only wheel
# instead of the 700 MB+ CUDA build that PyPI serves by default.
# Separate layer = cached independently, so a failed pip install below
# does not force a full re-download of PyTorch.
RUN pip install --no-cache-dir --timeout=600 \
    torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir --timeout=300 --retries=5 -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
