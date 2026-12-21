# Python 3.11 slim, pinned by version and digest for reproducible builds.
# To update: docker pull python:<version>-slim-<debian> and copy the index digest from `docker image inspect`.
FROM python:3.11.18-slim-trixie@sha256:d53230baf257e695b3d3096b8bfe47bb24ebde171eb74b9d3c5164cf017849cf

# Set working directory
WORKDIR /app

# Install system dependencies for python-docx
RUN apt-get update && apt-get install -y \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install pinned, hash-checked Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

# Copy all application files
COPY app.py .
COPY analyzer_client.py .
COPY certificate_generator.py .
COPY czech_names.py .
COPY data_utils.py .
COPY error_reporting.py .
COPY OpenData_-_seznam_jmen_k_2026-01-31_v2.csv .

# Run as an unprivileged user
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser
USER appuser

# Configure Streamlit for Azure App Service
RUN mkdir -p ~/.streamlit && printf '%s\n' \
    '[server]' \
    'port = 8000' \
    'address = "0.0.0.0"' \
    'headless = true' \
    '' \
    '[browser]' \
    'gatherUsageStats = false' \
    > ~/.streamlit/config.toml

# Expose port 8000 (Azure App Service default)
EXPOSE 8000

# Health check (python:slim has no curl)
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/_stcore/health', timeout=5)"]

# Run Streamlit
CMD ["streamlit", "run", "app.py", "--server.port=8000", "--server.address=0.0.0.0"]