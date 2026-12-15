from __future__ import annotations

import json
import os
from typing import Any

import httpx

from support import cache_get, cache_set

POOL = [
    {"name": "Museo de la ciudad", "category": "cultura", "indoor": True, "estimated_cost_usd": 25},
    {"name": "Galería municipal", "category": "cultura", "indoor": True, "estimated_cost_usd": 18},
    {"name": "Mercado cubierto", "category": "gastronomia", "indoor": True, "estimated_cost_usd": 22},
    {"name": "Cocina de barrio", "category": "gastronomia", "indoor": True, "estimated_cost_usd": 28},
    {"name": "Sala de cine", "category": "ocio", "indoor": True, "estimated_cost_usd": 14},
    {"name": "Mirador", "category": "naturaleza", "indoor": False, "estimated_cost_usd": 12},
    {"name": "Parque ribereño", "category": "naturaleza", "indoor": False, "estimated_cost_usd": 8},
    {"name": "Paseo por el centro", "category": "ocio", "indoor": False, "estimated_cost_usd": 15},
]

RAINY_NAMES = ("london", "londres", "seattle", "bergen", "bogota", "bogotá")
WET_CONDITIONS = {"rain", "storm", "snow"}


def _wet(day: dict) -> bool:
    return day["condition"] in WET_CONDITIONS or day["precipitation_probability"] >= 0.6


def fallback_forecast(destination: str, days: int) -> list[dict]:
    rainy = any(token in destination.strip().lower() for token in RAINY_NAMES)
    forecast = []
    for day in range(1, days + 1):
        if rainy:
            condition = "storm" if day % 4 == 0 else "rain"
            temp_c = float(11 + (day % 3))
            probability = 0.86 if condition == "storm" else 0.78
        else:
            condition = "clouds" if day % 3 == 0 else "clear"
            temp_c = float(18 + (day % 5))
            probability = 0.34 if condition == "clouds" else 0.12
        forecast.append(
            {
                "day": day,
                "condition": condition,
                "temp_c": temp_c,
                "precipitation_probability": probability,
            }
        )
    return forecast


def _map_condition(weather_id: int) -> str:
    if 200 <= weather_id < 300:
        return "storm"
    if 300 <= weather_id < 600:
        return "rain"
    if 600 <= weather_id < 700:
        return "snow"
    if weather_id == 800:
        return "clear"
    return "clouds"


def _aggregate_forecast(payload: dict, days: int) -> list[dict]:
    buckets: dict[str, list[dict]] = {}
    for item in payload.get("list", []):
        stamp = str(item.get("dt_txt", ""))
        if len(stamp) < 13:
            continue
        buckets.setdefault(stamp[:10], []).append(item)
    forecast = []
    for index, date in enumerate(sorted(buckets)[:days], start=1):
        samples = buckets[date]
        chosen = min(samples, key=lambda row: abs(int(str(row["dt_txt"])[11:13]) - 12))
        weather = (chosen.get("weather") or [{}])[0]
        weather_id = int(weather.get("id", 800))
        probability = float(chosen.get("pop", 0))
        forecast.append(
            {
                "day": index,
                "condition": _map_condition(weather_id),
                "temp_c": round(float(chosen["main"]["temp"]), 1),
                "precipitation_probability": round(min(max(probability, 0.0), 1.0), 2),
            }
        )
    return forecast


def _pad_forecast(forecast: list[dict], destination: str, days: int) -> tuple[list[dict], bool]:
    if len(forecast) >= days:
        trimmed = forecast[:days]
        for index, item in enumerate(trimmed, start=1):
            item["day"] = index
        return trimmed, False
    filler = fallback_forecast(destination, days)
    combined = list(forecast) + filler[len(forecast) :]
    return combined, True


async def _fetch_openweather(client: httpx.AsyncClient, destination: str, days: int, timeout: float) -> dict | None:
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not api_key:
        return None
    cache_key = f"smarttrip:openweather:{destination.strip().lower()}:{days}"
    cached = await cache_get(cache_key)
    if isinstance(cached, dict) and cached.get("list"):
        return cached
    geo = await client.get(
        "https://api.openweathermap.org/geo/1.0/direct",
        params={"q": destination, "limit": 1, "appid": api_key},
        timeout=timeout,
    )
    geo.raise_for_status()
    rows = geo.json()
    if not rows:
        return None
    lat = rows[0]["lat"]
    lon = rows[0]["lon"]
    forecast = await client.get(
        "https://api.openweathermap.org/data/2.5/forecast",
        params={"lat": lat, "lon": lon, "units": "metric", "appid": api_key},
        timeout=timeout,
    )
    forecast.raise_for_status()
    payload = {"lat": lat, "lon": lon, "list": forecast.json().get("list", [])}
    await cache_set(cache_key, payload)
    return payload


def _place_seed(feature: dict) -> dict | None:
    props = feature.get("properties") or {}
    name = props.get("name")
    if not name:
        return None
    categories = ",".join(props.get("categories") or [])
    indoor = any(token in categories for token in ("museum", "cinema", "restaurant", "gallery", "catering", "indoor"))
    if "catering" in categories or "restaurant" in categories:
        category = "gastronomia"
    elif indoor:
        category = "cultura"
    else:
        category = "naturaleza"
    return {
        "name": str(name),
        "category": category,
        "indoor": indoor,
        "estimated_cost_usd": 22 if indoor else 10,
    }


async def _fetch_places(client: httpx.AsyncClient, lat: float, lon: float, timeout: float) -> list[dict]:
    api_key = os.getenv("GEOAPIFY_API_KEY", "").strip()
    if not api_key:
        return []
    cache_key = f"smarttrip:geoapify:{round(lat, 3)}:{round(lon, 3)}"
    cached = await cache_get(cache_key)
    if isinstance(cached, list):
        return cached
    response = await client.get(
        "https://api.geoapify.com/v2/places",
        params={
            "categories": "tourism.sights,entertainment.culture,catering.restaurant",
            "filter": f"circle:{lon},{lat},5000",
            "limit": 20,
            "apiKey": api_key,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    seeds = []
    for feature in response.json().get("features", []):
        seed = _place_seed(feature)
        if seed is not None:
            seeds.append(seed)
    await cache_set(cache_key, seeds)
    return seeds


def rule_activities(destination: str, forecast: list[dict], places: list[dict]) -> list[dict]:
    indoor_pool = [item for item in places if item["indoor"]] or [item for item in POOL if item["indoor"]]
    outdoor_pool = [item for item in places if not item["indoor"]] or [item for item in POOL if not item["indoor"]]
    activities = []
    for day in forecast:
        wet = _wet(day)
        pool = indoor_pool if wet else outdoor_pool
        backup = [item for item in POOL if item["indoor"] is wet]
        if len(pool) < 2:
            pool = pool + backup
        for offset in (0, 1):
            seed = pool[(day["day"] + offset) % len(pool)]
            name = seed["name"]
            if destination.lower() not in name.lower():
                name = f"{name} en {destination}"
            activities.append(
                {
                    "day": day["day"],
                    "name": name,
                    "category": seed["category"],
                    "indoor": True if wet else bool(seed["indoor"]),
                    "estimated_cost_usd": float(seed["estimated_cost_usd"]),
                }
            )
    return activities


def _activities_match(activities: list[dict], forecast: list[dict]) -> bool:
    grouped: dict[int, list[dict]] = {}
    allowed = {"cultura", "naturaleza", "gastronomia", "ocio"}
    for activity in activities:
        day = activity.get("day")
        if not isinstance(day, int) or day < 1 or day > len(forecast):
            return False
        if activity.get("category") not in allowed:
            return False
        if not isinstance(activity.get("indoor"), bool):
            return False
        cost = activity.get("estimated_cost_usd")
        if not isinstance(cost, (int, float)) or cost < 0 or cost > 80:
            return False
        if not str(activity.get("name", "")).strip():
            return False
        if _wet(forecast[day - 1]) and not activity["indoor"]:
            return False
        grouped.setdefault(day, []).append(activity)
    return all(grouped.get(day["day"]) for day in forecast)


def _gemini_json(prompt: str, system_prompt: str) -> dict | None:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["LLM_API_KEY"])
    model = os.getenv("LLM_MODEL", "gemini-2.0-flash")
    response = client.models.generate_content(
        model=model,
        contents=f"{system_prompt}\n\n{prompt}",
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
    )
    text = getattr(response, "text", "") or ""
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        return None
    return parsed


async def _openai_json(client: httpx.AsyncClient, prompt: str, system_prompt: str, timeout: float) -> dict | None:
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    response = await client.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        json={
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        return None
    return parsed


async def _select_with_llm(
    client: httpx.AsyncClient,
    spec: dict,
    destination: str,
    forecast: list[dict],
    places: list[dict],
    timeout: float,
) -> list[dict] | None:
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = json.dumps(
        {
            "destination": destination,
            "forecast": forecast,
            "places": places[:12],
            "instruction": "Devuelve JSON con la clave activities. Exactamente dos actividades por día. En lluvia, tormenta o nieve, indoor true. estimated_cost_usd por persona, entre 0 y 40.",
        },
        ensure_ascii=False,
    )
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    try:
        if provider == "openai":
            parsed = await _openai_json(client, prompt, spec["system_prompt"], timeout)
        else:
            import asyncio

            parsed = await asyncio.to_thread(_gemini_json, prompt, spec["system_prompt"])
    except Exception:
        return None
    if not parsed:
        return None
    activities = parsed.get("activities")
    if not isinstance(activities, list) or not _activities_match(activities, forecast):
        return None
    cleaned = []
    for activity in activities:
        cleaned.append(
            {
                "day": int(activity["day"]),
                "name": str(activity["name"]).strip(),
                "category": activity["category"],
                "indoor": bool(activity["indoor"]),
                "estimated_cost_usd": round(float(activity["estimated_cost_usd"]), 2),
            }
        )
    return cleaned


async def build_weather_plan(body: dict, spec: dict, client: httpx.AsyncClient) -> dict[str, Any]:
    destination = str(body["destination"]).strip()
    days = int(body["days"])
    timeout = max(int(spec.get("timeout_ms", 12000)) / 1000, 1)
    simulate_failure = bool(body.get("simulate_api_failure"))
    fallback_used = False
    places: list[dict] = []
    coordinates: dict | None = None

    if simulate_failure:
        forecast = fallback_forecast(destination, days)
        fallback_used = True
    else:
        try:
            coordinates = await _fetch_openweather(client, destination, days, timeout)
        except Exception:
            coordinates = None
        if coordinates and coordinates.get("list"):
            forecast, padded = _pad_forecast(_aggregate_forecast(coordinates, days), destination, days)
            fallback_used = padded or len(forecast) < days
            if len(forecast) < days:
                forecast = fallback_forecast(destination, days)
                fallback_used = True
        else:
            forecast = fallback_forecast(destination, days)
            fallback_used = True
        if coordinates and not simulate_failure:
            try:
                places = await _fetch_places(client, float(coordinates["lat"]), float(coordinates["lon"]), timeout)
            except Exception:
                places = []
                fallback_used = True
            if not places:
                fallback_used = True

    activities = None if simulate_failure else await _select_with_llm(client, spec, destination, forecast, places, timeout)
    if activities is None:
        activities = rule_activities(destination, forecast, places)
        if not simulate_failure and os.getenv("LLM_API_KEY", "").strip():
            fallback_used = True
        if simulate_failure or not os.getenv("LLM_API_KEY", "").strip():
            fallback_used = True

    return {
        "agent_id": "weather-routes-agent",
        "destination": destination,
        "days": days,
        "fallback_used": fallback_used,
        "forecast": forecast,
        "activities": activities,
    }
