FROM python:3.11.11-slim-bookworm AS build

WORKDIR /deps
COPY services/orchestrator/requirements.txt requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11.11-slim-bookworm AS runtime

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser
WORKDIR /app/services/orchestrator
COPY --link --from=build /install /usr/local
COPY --link specs /specs
COPY --link services/common /app/services/common
COPY --link services/orchestrator/app /app/services/orchestrator/app
USER appuser
ENV SPECS_DIR=/specs \
    PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
