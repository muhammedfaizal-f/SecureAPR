FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==8.3.3 \
    && useradd --no-create-home --uid 10001 sandbox
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
WORKDIR /workspace
USER 10001