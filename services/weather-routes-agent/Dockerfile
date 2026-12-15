FROM python:3.11.11-slim-bookworm AS build

WORKDIR /deps
COPY services/weather-routes-agent/requirements.txt requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11.11-slim-bookworm AS runtime

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser
WORKDIR /app/services/weather-routes-agent
COPY --link --from=build /install /usr/local
COPY --link specs /specs
COPY --link services/common /app/services/common
COPY --link services/weather-routes-agent/app /app/services/weather-routes-agent/app
USER appuser
ENV SPECS_DIR=/specs \
    PYTHONUNBUFFERED=1
EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
