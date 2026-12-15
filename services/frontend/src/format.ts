const moneyFormat = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export function money(value: number): string {
  return moneyFormat.format(value);
}

export const styleLabels: Record<string, string> = {
  economico: "Económico",
  equilibrado: "Equilibrado",
  confort: "Confort",
};

export const weatherLabels: Record<string, string> = {
  clear: "Despejado",
  clouds: "Nublado",
  rain: "Lluvia",
  storm: "Tormenta",
  snow: "Nieve",
};

export const agentLabels: Record<string, string> = {
  orchestrator: "Orquestador",
  "weather-routes-agent": "Clima y rutas",
  "budget-agent": "Presupuesto",
};

export const stepLabels: Record<string, string> = {
  clima_y_actividades: "Clima y actividades",
  calcular_presupuesto: "Cálculo de presupuesto",
  ajustar_presupuesto: "Ajuste de presupuesto",
  validar_plan_final: "Validación del plan",
};
