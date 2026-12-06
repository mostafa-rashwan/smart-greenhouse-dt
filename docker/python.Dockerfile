# Image for the Python services (sim, twin, recorder). Editable install so ghdt finds contracts/ at /app.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY pyproject.toml README.md ./
COPY src ./src
COPY contracts ./contracts
RUN pip install -e .
