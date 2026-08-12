ARG PYTHON_IMAGE=python:3.12-slim@sha256:229a2c5bfa27522db7815ea81f9bed70af17ccb9de9fc7ad142b1877b5830d36
FROM ${PYTHON_IMAGE} AS build

WORKDIR /build
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
RUN python -m pip install --no-cache-dir --upgrade "pip==26.2.1" \
    && python -m pip install --no-cache-dir --no-deps --target /opt/app .

FROM ${PYTHON_IMAGE}

# The runtime needs Python and the application only. Removing the package
# installer also removes its vendored build libraries from the attack surface.
RUN python -m pip uninstall --yes pip
COPY --from=build /opt/app /opt/app
ENV PYTHONPATH=/opt/app

# Run against whatever directory is mounted here, so the relative defaults
# (config.json, generated/) resolve to the user's own files.
WORKDIR /work

ENTRYPOINT ["python", "-m", "mcp_config_sync"]
CMD ["--help"]
