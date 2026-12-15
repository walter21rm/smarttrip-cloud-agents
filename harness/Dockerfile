FROM python:3.11.11-slim-bookworm AS runtime

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser
WORKDIR /app

COPY harness/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY specs /specs
COPY harness/run_harness.py /app/run_harness.py
COPY harness/datasets /app/datasets
RUN chown -R appuser:appuser /app

USER appuser
ENV SPECS_DIR=/specs \
    ORCHESTRATOR_URL=http://orchestrator-service:8000 \
    PYTHONUNBUFFERED=1

CMD ["python", "run_harness.py"]
