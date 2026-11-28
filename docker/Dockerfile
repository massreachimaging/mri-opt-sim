# Container image for the Mass Reach Imaging magnet optimiser's simulator (mri-opt-sim).
#
# Runs on Azure spot machines started by the system; the entrypoint is the `mriopt-sim` command
# (`mriopt-sim agent` in production, `mriopt-sim version` to inspect). Base images are pinned by
# digest and Python dependencies by the committed uv lock file, so the image digest recorded
# with every run identifies exactly what ran (system document, section 17).
#
# Build from the repository root:  docker build -f docker/Dockerfile -t mri-opt-sim:dev .

# python:3.12-slim-bookworm, multi-arch index digest, fetched 2026-11-28.
ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
# ghcr.io/astral-sh/uv:0.11.32, index digest, fetched 2026-11-28.
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE} AS runtime

# libquadmath0: needed by the OpenBLAS that the NGSolve wheels bundle (through its libgfortran).
# NGSolve's core libraries need nothing else from the system; only its GUI modules, which the
# simulator never imports, would need X11 and OpenGL.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libquadmath0 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=uv /uv /uvx /usr/local/bin/

# A non-root user owns and runs everything.
RUN groupadd --system --gid 1000 mriopt \
    && useradd --system --uid 1000 --gid mriopt --create-home --home-dir /home/mriopt mriopt

WORKDIR /app
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1 \
    PYTHONUNBUFFERED=1

# Install the dependencies first (cached unless the lock file changes), then the package itself.
COPY --chown=mriopt:mriopt pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --no-install-project --python /usr/local/bin/python3.12
COPY --chown=mriopt:mriopt src ./src
COPY --chown=mriopt:mriopt schema ./schema
RUN uv sync --locked --no-dev --no-editable --python /usr/local/bin/python3.12 \
    && chown -R mriopt:mriopt /app

# Where the agent spools outgoing messages and snapshots before the API confirms them.
RUN mkdir -p /var/lib/mriopt/spool && chown -R mriopt:mriopt /var/lib/mriopt
VOLUME ["/var/lib/mriopt"]

USER mriopt
ENV PATH="/app/.venv/bin:${PATH}" \
    MRIOPT_SPOOL_DIR=/var/lib/mriopt/spool

LABEL org.opencontainers.image.title="mri-opt-sim" \
      org.opencontainers.image.description="Mass Reach Imaging magnet optimiser: the simulator" \
      org.opencontainers.image.source="https://github.com/massreachimaging/mri-opt-sim" \
      org.opencontainers.image.licenses="MIT"

ENTRYPOINT ["mriopt-sim"]
CMD ["version"]
