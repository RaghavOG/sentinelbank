FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY src ./src
COPY evals/results ./evals/results
COPY evals/history.json evals/routing.json ./evals/
RUN pip install --no-cache-dir --no-deps . && useradd --create-home app && mkdir data && chown app data
USER app
ENV SENTINEL_DB=/app/data/bank.db
EXPOSE 8000
# Keys are passed at run time, never baked into the image.
CMD ["uvicorn", "sentinelbank.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
