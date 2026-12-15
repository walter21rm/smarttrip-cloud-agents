from __future__ import annotations

STYLE_RATES_CENTS = {
    "economico": {"lodging": 3000, "food": 1800, "local_transport": 600},
    "equilibrado": {"lodging": 7500, "food": 3500, "local_transport": 1200},
    "confort": {"lodging": 16000, "food": 7000, "local_transport": 3000},
}


def dollars(cents: int) -> float:
    return round(cents / 100, 2)


def _activity_cents(activity: dict, travelers: int) -> int:
    return int(round(float(activity["estimated_cost_usd"]) * 100)) * travelers


def _most_expensive(activities: list[dict]) -> dict | None:
    paid = [item for item in activities if float(item["estimated_cost_usd"]) > 0]
    if not paid:
        return None
    return max(paid, key=lambda item: (float(item["estimated_cost_usd"]), item["name"]))


def prune_activities(
    activities: list[dict],
    iteration: int,
    travelers: int,
    fixed_cents: int,
    max_cents: int,
) -> tuple[list[dict], list[str]]:
    kept = [dict(item) for item in activities]
    suggestions: list[str] = []
    if iteration <= 0:
        return kept, suggestions

    def total_of(items: list[dict]) -> int:
        return fixed_cents + sum(_activity_cents(item, travelers) for item in items)

    drops_left = 1 if iteration == 1 else 100
    while drops_left > 0:
        current = total_of(kept)
        if iteration >= 2 and current <= max_cents:
            break
        target = _most_expensive(kept)
        if target is None:
            break
        kept.remove(target)
        suggestions.append(
            f"Quitar «{target['name']}» del día {target['day']} para bajar el costo."
        )
        drops_left -= 1
        if iteration == 1:
            break
    return kept, suggestions


def estimate_budget(body: dict) -> dict:
    days = int(body["days"])
    travelers = int(body["travelers"])
    iteration = int(body["iteration"])
    max_cents = int(round(float(body["max_budget_usd"]) * 100))
    rates = STYLE_RATES_CENTS[body["travel_style"]]
    per_day_fixed = (rates["lodging"] + rates["food"] + rates["local_transport"]) * travelers
    fixed_cents = per_day_fixed * days
    kept, suggestions = prune_activities(
        list(body["activities"]),
        iteration,
        travelers,
        fixed_cents,
        max_cents,
    )
    activity_cents = sum(_activity_cents(item, travelers) for item in kept)
    total_cents = fixed_cents + activity_cents
    within = total_cents <= max_cents
    if not within and not suggestions:
        if fixed_cents > max_cents:
            suggestions.append(
                "El costo fijo de alojamiento, comida y transporte supera el presupuesto máximo."
            )
        else:
            suggestions.append("El total todavía supera el presupuesto máximo.")

    daily = []
    for day in range(1, days + 1):
        day_activities = sum(_activity_cents(item, travelers) for item in kept if int(item["day"]) == day)
        lodging = rates["lodging"] * travelers
        food = rates["food"] * travelers
        transport = rates["local_transport"] * travelers
        subtotal = lodging + food + transport + day_activities
        daily.append(
            {
                "day": day,
                "lodging": dollars(lodging),
                "food": dollars(food),
                "local_transport": dollars(transport),
                "activities": dollars(day_activities),
                "subtotal": dollars(subtotal),
            }
        )

    normalized_activities = []
    for item in kept:
        normalized_activities.append(
            {
                "day": int(item["day"]),
                "name": str(item["name"]),
                "category": item["category"],
                "indoor": bool(item["indoor"]),
                "estimated_cost_usd": round(float(item["estimated_cost_usd"]), 2),
            }
        )

    return {
        "agent_id": "budget-agent",
        "currency": "USD",
        "total_cost": dollars(total_cents),
        "max_budget_usd": dollars(max_cents),
        "within_budget": within,
        "minimum_cost": dollars(fixed_cents),
        "breakdown": {
            "lodging": dollars(rates["lodging"] * travelers * days),
            "food": dollars(rates["food"] * travelers * days),
            "local_transport": dollars(rates["local_transport"] * travelers * days),
            "activities": dollars(activity_cents),
        },
        "daily": daily,
        "activities": normalized_activities,
        "cut_suggestions": suggestions,
        "iteration": iteration,
    }
