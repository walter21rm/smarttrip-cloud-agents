import type { FinalPlan, TripFormValues } from "./types";

export async function createPlan(values: TripFormValues): Promise<FinalPlan> {
  const response = await fetch("/api/v1/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(values),
  });
  const payload: unknown = await response.json();
  if (!response.ok) {
    const errors = readErrors(payload);
    throw new Error(errors ?? "No se pudo armar el itinerario.");
  }
  return payload as FinalPlan;
}

function readErrors(payload: unknown): string | null {
  if (!payload || typeof payload !== "object" || !("detail" in payload)) {
    return null;
  }
  const detail = payload.detail;
  if (!detail || typeof detail !== "object" || !("errors" in detail)) {
    return null;
  }
  const errors = detail.errors;
  if (!Array.isArray(errors)) {
    return null;
  }
  return errors.filter((item): item is string => typeof item === "string").join(" ");
}
