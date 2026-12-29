FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir . && python -c "import wqu_chatbot.api"
ARG REVISION=development
ENV WQU_REVISION=$REVISION
LABEL org.opencontainers.image.revision=$REVISION
USER 1000:1000
CMD ["uvicorn", "wqu_chatbot.api:app", "--host", "127.0.0.1", "--port", "8000", "--no-proxy-headers"]
