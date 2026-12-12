FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
COPY config ./config
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH" \
    DONOR_COMPASS_HOME=/data \
    DONOR_COMPASS_MODEL=/app/config/model_config.json \
    DONOR_COMPASS_HOST=0.0.0.0 \
    DONOR_COMPASS_PORT=8766
VOLUME /data
EXPOSE 8766

ENTRYPOINT ["python", "-m", "donor_compass"]
CMD ["serve-http"]
