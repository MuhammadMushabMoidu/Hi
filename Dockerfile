FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /srv/hi
COPY requirements.txt requirements-cloud.txt ./
RUN pip install --no-cache-dir -r requirements-cloud.txt && python -m playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/* && useradd -m hi
COPY app.py cloud.py index.html pair.html ./
USER hi
CMD ["python","cloud.py"]
