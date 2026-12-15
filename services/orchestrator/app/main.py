from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from support import error_body, load_schema, load_yaml, redis_health, validation_errors

from app.planning import create_plan


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient()
    app.state.orchestrator_spec = load_yaml("agents/orchestrator.spec.yaml")
    app.state.weather_spec = load_yaml("agents/weather_agent.spec.yaml")
    app.state.budget_spec = load_yaml("agents/budget_agent.spec.yaml")
    app.state.request_schema = load_schema("plan_request.schema.json")
    app.state.weather_schema = load_schema("weather_routes_output.schema.json")
    app.state.budget_schema = load_schema("budget_output.schema.json")
    app.state.final_schema = load_schema("final_plan.schema.json")
    yield
    await app.state.http.aclose()


app = FastAPI(title="SmartTrip Orchestrator", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "service": "orchestrator", "redis": await redis_health()}


@app.post("/api/v1/plan")
async def plan(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=422, content=error_body(["(raíz): el cuerpo debe ser JSON"]))
    if not isinstance(body, dict):
        return JSONResponse(status_code=422, content=error_body(["(raíz): se esperaba un objeto"]))
    errors = validation_errors(body, app.state.request_schema)
    if errors:
        return JSONResponse(status_code=422, content=error_body(errors))
    try:
        result = await create_plan(
            body,
            app.state.http,
            app.state.orchestrator_spec,
            app.state.weather_spec,
            app.state.budget_spec,
            app.state.weather_schema,
            app.state.budget_schema,
            app.state.final_schema,
        )
    except Exception as exc:
        return JSONResponse(status_code=502, content=error_body([str(exc)]))
    return result
