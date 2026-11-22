# Single container: FastAPI serves the API (/api) and the exported Next.js site (/).
#   docker build -t campus-crackers .
#   docker run -p 8000:8000 -e DEMO_MODE=on campus-crackers        # offline demo, no OpenAI key
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG NEXT_PUBLIC_API_URL=/api
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    STATIC_DIR=/app/static DEMO_CORPUS_DIR=/app/demo_corpus \
    CHROMA_PERSIST_DIRECTORY=/app/data/chroma DATABASE_URL=sqlite:////app/data/campus.db \
    PORT=8000
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY evaluation/corpus ./demo_corpus
COPY --from=web /web/out ./static
RUN useradd -m appuser && mkdir -p /app/data && chown -R appuser /app/data
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD python -c "import os,urllib.request as u; u.urlopen('http://localhost:%s/api/health' % os.environ.get('PORT','8000'))"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
