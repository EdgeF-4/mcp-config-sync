FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
RUN pip install --no-cache-dir .

# Run against whatever directory is mounted here, so the relative defaults
# (config.json, dist/) resolve to the user's own files.
WORKDIR /work

ENTRYPOINT ["mcp-config-sync"]
CMD ["--help"]
