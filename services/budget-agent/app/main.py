from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from support import error_body, load_openapi_component, load_schema, redis_health, validation_errors

from app.logic import estimate_budget


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.request_schema = load_openapi_component("openapi/budget_agent.openapi.yaml", "BudgetRequest")
    app.state.output_schema = load_schema("budget_output.schema.json")
    yield
    app.state.request_schema = None


app = FastAPI(title="SmartTrip Budget Agent", version="1.0.0", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "budget-agent", "redis": await redis_health()}


@app.post("/v1/budget")
async def create_budget(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=422, content=error_body(["(raíz): el cuerpo debe ser JSON"]))
    if not isinstance(body, dict):
        return JSONResponse(status_code=422, content=error_body(["(raíz): se esperaba un objeto"]))
    errors = validation_errors(body, app.state.request_schema)
    if errors:
        return JSONResponse(status_code=422, content=error_body(errors))
    estimate = estimate_budget(body)
    output_errors = validation_errors(estimate, app.state.output_schema)
    if output_errors:
        return JSONResponse(status_code=500, content=error_body(output_errors))
    return estimate
