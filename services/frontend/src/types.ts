export type TravelStyle = "economico" | "equilibrado" | "confort";

export type TripFormValues = {
  destination: string;
  days: number;
  max_budget_usd: number;
  travel_style: TravelStyle;
  travelers: number;
};

export type Activity = {
  day: number;
  name: string;
  category: "cultura" | "naturaleza" | "gastronomia" | "ocio";
  indoor: boolean;
  estimated_cost_usd: number;
};

export type TraceStep = {
  agent_id: "orchestrator" | "weather-routes-agent" | "budget-agent";
  step: string;
  latency_ms: number;
  iteration: number;
  validations: string[];
};

export type DayPlan = {
  day: number;
  weather: {
    condition: "clear" | "clouds" | "rain" | "storm" | "snow";
    temp_c: number;
    precipitation_probability: number;
  };
  activities: Activity[];
  costs: {
    lodging: number;
    food: number;
    local_transport: number;
    activities: number;
    subtotal: number;
  };
};

export type FinalPlan = {
  plan_id: string;
  status: "approved" | "rejected";
  request: TripFormValues;
  itinerary: DayPlan[];
  cost_summary: {
    currency: "USD";
    total_cost: number;
    max_budget_usd: number;
    within_budget: boolean;
    breakdown: {
      lodging: number;
      food: number;
      local_transport: number;
      activities: number;
    };
  };
  trace: TraceStep[];
  adjustments: number;
  fallback_used: boolean;
  rejection_reason: string | null;
};
