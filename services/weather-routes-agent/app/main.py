from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from support import error_body, load_schema, load_yaml, redis_health, validation_errors

from app.logic import build_weather_plan


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient()
    app.state.spec = load_yaml("agents/weather_agent.spec.yaml")
    app.state.request_schema = load_schema("plan_request.schema.json")
    app.state.output_schema = load_schema("weather_routes_output.schema.json")
    yield
    await app.state.http.aclose()


app = FastAPI(title="SmartTrip Weather Routes Agent", version="1.0.0", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "weather-routes-agent", "redis": await redis_health()}


@app.post("/v1/plan")
async def create_weather_plan(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=422, content=error_body(["(raíz): el cuerpo debe ser JSON"]))
    if not isinstance(body, dict):
        return JSONResponse(status_code=422, content=error_body(["(raíz): se esperaba un objeto"]))
    errors = validation_errors(body, app.state.request_schema)
    if errors:
        return JSONResponse(status_code=422, content=error_body(errors))
    plan = await build_weather_plan(body, app.state.spec, app.state.http)
    output_errors = validation_errors(plan, app.state.output_schema)
    if output_errors:
        return JSONResponse(status_code=500, content=error_body(output_errors))
    return plan
