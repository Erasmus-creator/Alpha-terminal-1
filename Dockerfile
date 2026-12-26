FROM node:22-slim AS web
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci
COPY web ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app/engine
COPY engine/pyproject.toml ./
COPY engine/alpha_terminal ./alpha_terminal
RUN pip install --no-cache-dir ".[api]"
COPY --from=web /app/web/out /app/web/out
ENV ALPHA_DATA=/app/web/out/data ALPHA_SITE=/app/web/out ALPHA_CACHE=/tmp/cache
EXPOSE 8000
# Data is downloaded at start so the image never ships third-party prices.
CMD ["sh", "-c", "python -m alpha_terminal.pipeline --out $ALPHA_DATA && exec uvicorn alpha_terminal.api:app --host 0.0.0.0 --port 8000"]
