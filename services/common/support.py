from __future__ import annotations

import copy
import json
import os
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


def specs_dir() -> Path:
    configured = os.getenv("SPECS_DIR")
    if configured:
        return Path(configured)
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "specs"
        if (candidate / "schemas").is_dir():
            return candidate
    return Path("/specs")


def load_yaml(relative: str) -> dict:
    path = specs_dir() / relative
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError(f"La spec no es un objeto YAML: {path}")
    return data


def load_schema(name: str) -> dict:
    path = specs_dir() / "schemas" / name
    return json.loads(path.read_text(encoding="utf-8"))


def load_openapi_component(openapi_relative: str, component: str) -> dict:
    document = load_yaml(openapi_relative)
    schemas = document["components"]["schemas"]

    def walk(node):
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
                name = ref.rsplit("/", 1)[-1]
                return walk(copy.deepcopy(schemas[name]))
            return {key: walk(value) for key, value in node.items()}
        if isinstance(node, list):
            return [walk(item) for item in node]
        return node

    return walk(copy.deepcopy(schemas[component]))


def validation_errors(instance: object, schema: dict) -> list[str]:
    validator = Draft202012Validator(schema)
    found = sorted(validator.iter_errors(instance), key=lambda item: list(item.path))
    messages: list[str] = []
    for error in found:
        location = "/".join(str(part) for part in error.path) or "(raíz)"
        messages.append(f"{location}: {error.message}")
    return messages


def error_body(errors: list[str]) -> dict:
    return {"detail": {"errors": errors}}


async def open_redis():
    url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    try:
        import redis.asyncio as redis_async

        client = redis_async.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=0.4,
            socket_timeout=0.4,
        )
        await client.ping()
        return client
    except Exception:
        return None


async def redis_health() -> str:
    client = await open_redis()
    if client is None:
        return "down"
    await client.aclose()
    return "up"


async def cache_get(key: str):
    client = await open_redis()
    if client is None:
        return None
    try:
        raw = await client.get(key)
        if not raw:
            return None
        return json.loads(raw)
    except Exception:
        return None
    finally:
        await client.aclose()


async def cache_set(key: str, value: object, ttl_seconds: int = 3600) -> None:
    client = await open_redis()
    if client is None:
        return
    try:
        await client.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)
    except Exception:
        return
    finally:
        await client.aclose()
