# Container image for Diabetes Chatbot API
# Uses Python 3.10 slim for broad wheel compatibility on Linux

FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system deps required by some Python packages (poppler/pillow/tesseract not installed here)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential gcc libpq-dev libpoppler-cpp-dev poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

# Copy project
COPY . /app

# Ensure PYTHONPATH so imports like `from chatbot...` and `from db...` work
ENV PYTHONPATH=/app/CODE:/app/src

# Expose application port
EXPOSE 5000

# Copy entrypoint
COPY docker/entrypoint.sh /app/docker/entrypoint.sh
RUN chmod +x /app/docker/entrypoint.sh

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["python", "CODE/app.py"]
