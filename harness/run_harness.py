from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = Path(__file__).resolve().parent
SPECS_DIR = Path(os.getenv("SPECS_DIR", ROOT / "specs"))
CASES_PATH = Path(os.getenv("CASES_PATH", APP_DIR / "datasets" / "eval_cases.json"))
REPORT_PATH = Path(os.getenv("REPORT_PATH", APP_DIR / "harness_report.json"))
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://127.0.0.1:8000").rstrip("/")


def load_schema() -> dict:
    return json.loads((SPECS_DIR / "schemas" / "final_plan.schema.json").read_text(encoding="utf-8"))


def schema_errors(instance: object, schema: dict) -> list[str]:
    validator = Draft202012Validator(schema)
    found = sorted(validator.iter_errors(instance), key=lambda item: list(item.path))
    return [error.message for error in found]


def latency_by_agent(plan: dict) -> dict[str, list[int]]:
    grouped: dict[str, list[int]] = {}
    for step in plan.get("trace", []):
        grouped.setdefault(step["agent_id"], []).append(int(step["latency_ms"]))
    return grouped


def indoor_majority(plan: dict) -> bool:
    indoor = 0
    outdoor = 0
    for day in plan.get("itinerary", []):
        for activity in day.get("activities", []):
            if activity.get("indoor"):
                indoor += 1
            else:
                outdoor += 1
    return indoor > 0 and indoor >= outdoor


def evaluate_case(client: httpx.Client, case: dict, schema: dict) -> dict:
    started = client.post(f"{ORCHESTRATOR_URL}/api/v1/plan", json=case["request"])
    result = {
        "id": case["id"],
        "description": case["description"],
        "http_status": started.status_code,
        "passed": False,
        "checks": [],
    }
    if case["expect"] == "validation_error":
        passed = started.status_code == 422
        result["checks"].append({"name": "rechazo_de_esquema", "passed": passed})
        result["passed"] = passed
        return result

    if started.status_code >= 500:
        result["checks"].append({"name": "sin_error_500", "passed": False})
        return result

    plan = started.json()
    errors = schema_errors(plan, schema)
    schema_ok = started.status_code == 200 and not errors
    result["checks"].append({"name": "final_plan.schema.json", "passed": schema_ok, "errors": errors})
    if not schema_ok:
        return result

    status_ok = plan["status"] == case["expect"]
    result["checks"].append({"name": "estado_esperado", "passed": status_ok})
    total = float(plan["cost_summary"]["total_cost"])
    maximum = float(plan["cost_summary"]["max_budget_usd"])
    if plan["status"] == "approved":
        budget_ok = total <= maximum and plan["cost_summary"]["within_budget"] is True
    else:
        budget_ok = total > maximum and plan["cost_summary"]["within_budget"] is False
    result["checks"].append({"name": "guardrail_presupuesto", "passed": budget_ok})

    fallback_ok = True
    if case.get("expect_fallback"):
        fallback_ok = plan["fallback_used"] is True and started.status_code != 500
        result["checks"].append({"name": "resiliencia_api", "passed": fallback_ok})

    indoor_ok = True
    if case.get("expect_indoor_majority"):
        indoor_ok = indoor_majority(plan)
        result["checks"].append({"name": "actividades_de_interior", "passed": indoor_ok})

    result["latencies"] = latency_by_agent(plan)
    result["passed"] = status_ok and budget_ok and fallback_ok and indoor_ok
    return result


def average(values: list[int]) -> float:
    if not values:
        return 0
    return round(sum(values) / len(values), 2)


def main() -> int:
    schema = load_schema()
    dataset = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = dataset["cases"]
    results = []
    latencies: dict[str, list[int]] = {}
    with httpx.Client(timeout=40) as client:
        for case in cases:
            try:
                result = evaluate_case(client, case, schema)
            except Exception as exc:
                result = {
                    "id": case["id"],
                    "description": case["description"],
                    "passed": False,
                    "checks": [{"name": "ejecucion", "passed": False, "errors": [str(exc)]}],
                }
            results.append(result)
            for agent_id, samples in result.get("latencies", {}).items():
                latencies.setdefault(agent_id, []).extend(samples)
            state = "ok" if result["passed"] else "fallo"
            print(f"[{state}] {result['id']}: {result['description']}")

    passed = sum(1 for result in results if result["passed"])
    plan_results = [result for result in results if result["id"] != "estres-esquema"]
    schema_passed = sum(
        1
        for result in plan_results
        if any(check["name"] == "final_plan.schema.json" and check["passed"] for check in result["checks"])
    )
    report = {
        "success_rate": round(passed / len(results), 4) if results else 0,
        "spec_compliance": round(schema_passed / len(plan_results), 4) if plan_results else 0,
        "cases_total": len(results),
        "cases_passed": passed,
        "average_latency_ms_by_agent": {agent: average(samples) for agent, samples in sorted(latencies.items())},
        "results": results,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Éxito {report['success_rate']:.0%} · cumplimiento de specs {report['spec_compliance']:.0%} · reporte {REPORT_PATH}"
    )
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
