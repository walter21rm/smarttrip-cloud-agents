from __future__ import annotations

import os
import time
import uuid

import httpx

from support import cache_set, validation_errors


def _money_fits(total: float, maximum: float) -> bool:
    return round(float(total) + 1e-9, 2) <= round(float(maximum) + 1e-9, 2)


async def _post_json(
    client: httpx.AsyncClient,
    url: str,
    payload: dict,
    timeout: float,
    retries: int,
) -> dict:
    last_error: Exception | None = None
    for _ in range(retries + 1):
        try:
            response = await client.post(url, json=payload, timeout=timeout)
        except Exception as exc:
            last_error = exc
            continue
        if response.status_code >= 500:
            last_error = RuntimeError(f"{url} respondió {response.status_code}")
            continue
        if response.status_code >= 400:
            detail = response.text[:300]
            raise RuntimeError(f"{url} rechazó la solicitud ({response.status_code}): {detail}")
        data = response.json()
        if not isinstance(data, dict):
            raise RuntimeError(f"{url} no devolvió un objeto JSON")
        return data
    raise RuntimeError(f"No se pudo contactar a {url}: {last_error}")


def _public_request(body: dict) -> dict:
    return {
        "destination": str(body["destination"]).strip(),
        "days": int(body["days"]),
        "max_budget_usd": round(float(body["max_budget_usd"]), 2),
        "travel_style": body["travel_style"],
        "travelers": int(body["travelers"]),
    }


def _build_itinerary(days: int, forecast: list[dict], daily: list[dict], activities: list[dict]) -> list[dict]:
    forecast_by_day = {int(item["day"]): item for item in forecast}
    daily_by_day = {int(item["day"]): item for item in daily}
    itinerary = []
    for day in range(1, days + 1):
        weather = forecast_by_day[day]
        costs = daily_by_day[day]
        itinerary.append(
            {
                "day": day,
                "weather": {
                    "condition": weather["condition"],
                    "temp_c": weather["temp_c"],
                    "precipitation_probability": weather["precipitation_probability"],
                },
                "activities": [item for item in activities if int(item["day"]) == day],
                "costs": {
                    "lodging": costs["lodging"],
                    "food": costs["food"],
                    "local_transport": costs["local_transport"],
                    "activities": costs["activities"],
                    "subtotal": costs["subtotal"],
                },
            }
        )
    return itinerary


async def create_plan(
    body: dict,
    client: httpx.AsyncClient,
    orchestrator_spec: dict,
    weather_spec: dict,
    budget_spec: dict,
    weather_schema: dict,
    budget_schema: dict,
    final_schema: dict,
) -> dict:
    retries = int(orchestrator_spec.get("max_retries", 2))
    weather_timeout = max(int(weather_spec.get("timeout_ms", 12000)) / 1000, 1)
    budget_timeout = max(int(budget_spec.get("timeout_ms", 4000)) / 1000, 1)
    weather_url = os.getenv("WEATHER_AGENT_URL", "http://localhost:8001").rstrip("/") + "/v1/plan"
    budget_url = os.getenv("BUDGET_AGENT_URL", "http://localhost:8002").rstrip("/") + "/v1/budget"
    trace: list[dict] = []

    started = time.perf_counter()
    weather = await _post_json(client, weather_url, body, weather_timeout, retries)
    weather_errors = validation_errors(weather, weather_schema)
    if weather_errors:
        raise RuntimeError("El agente de clima devolvió un JSON fuera de esquema: " + "; ".join(weather_errors))
    trace.append(
        {
            "agent_id": "weather-routes-agent",
            "step": "clima_y_actividades",
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "iteration": 0,
            "validations": ["weather_routes_output.schema.json: ok"],
        }
    )

    activities = weather["activities"]
    budget: dict | None = None
    adjustments = 0
    request = _public_request(body)
    for iteration in range(3):
        payload = {
            **request,
            "activities": activities,
            "iteration": iteration,
        }
        started = time.perf_counter()
        budget = await _post_json(client, budget_url, payload, budget_timeout, retries)
        budget_errors = validation_errors(budget, budget_schema)
        if budget_errors:
            raise RuntimeError("El agente de presupuesto devolvió un JSON fuera de esquema: " + "; ".join(budget_errors))
        trace.append(
            {
                "agent_id": "budget-agent",
                "step": "calcular_presupuesto" if iteration == 0 else "ajustar_presupuesto",
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "iteration": iteration,
                "validations": ["budget_output.schema.json: ok"],
            }
        )
        if _money_fits(budget["total_cost"], budget["max_budget_usd"]) or iteration == 2:
            break
        adjustments += 1
        activities = budget["activities"]

    if budget is None:
        raise RuntimeError("No hubo respuesta del agente de presupuesto")

    fits = _money_fits(budget["total_cost"], request["max_budget_usd"])
    if fits:
        status = "approved"
        reason = None
        validations = ["final_plan.schema.json: ok", "total_cost <= max_budget_usd"]
    else:
        status = "rejected"
        if float(budget["minimum_cost"]) > float(request["max_budget_usd"]):
            reason = "El costo mínimo de alojamiento, comida y transporte supera el presupuesto máximo."
        else:
            reason = "No fue posible ajustar el itinerario dentro del presupuesto en dos iteraciones."
        validations = ["final_plan.schema.json: ok", "plan rechazado por presupuesto"]

    trace.append(
        {
            "agent_id": "orchestrator",
            "step": "validar_plan_final",
            "latency_ms": 0,
            "iteration": adjustments,
            "validations": validations,
        }
    )
    plan = {
        "plan_id": uuid.uuid4().hex,
        "status": status,
        "request": request,
        "itinerary": _build_itinerary(request["days"], weather["forecast"], budget["daily"], budget["activities"]),
        "cost_summary": {
            "currency": "USD",
            "total_cost": budget["total_cost"],
            "max_budget_usd": request["max_budget_usd"],
            "within_budget": fits,
            "breakdown": budget["breakdown"],
        },
        "trace": trace,
        "adjustments": adjustments,
        "fallback_used": bool(weather["fallback_used"]),
        "rejection_reason": reason,
    }
    final_errors = validation_errors(plan, final_schema)
    if final_errors:
        raise RuntimeError("El plan final no cumple el esquema: " + "; ".join(final_errors))
    await cache_set(f"smarttrip:trace:{plan['plan_id']}", plan["trace"], ttl_seconds=86400)
    return plan
