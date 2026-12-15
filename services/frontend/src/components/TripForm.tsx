import { useState, type FormEvent } from "react";
import { motion, useReducedMotion } from "motion/react";
import { pressTransition } from "../motionPresets";
import type { TravelStyle, TripFormValues } from "../types";

const initialValues: TripFormValues = {
  destination: "Barcelona",
  days: 4,
  max_budget_usd: 2500,
  travel_style: "equilibrado",
  travelers: 4,
};

const styles: { id: TravelStyle; title: string; detail: string }[] = [
  { id: "economico", title: "Económico", detail: "54 USD fijos por persona y día, antes de actividades." },
  { id: "equilibrado", title: "Equilibrado", detail: "122 USD fijos por persona y día, antes de actividades." },
  { id: "confort", title: "Confort", detail: "260 USD fijos por persona y día, antes de actividades." },
];

type TripFormProps = {
  loading: boolean;
  onSubmit: (values: TripFormValues) => void;
};

export function TripForm({ loading, onSubmit }: TripFormProps) {
  const [values, setValues] = useState<TripFormValues>(initialValues);
  const reducedMotion = useReducedMotion() ?? false;

  function update<K extends keyof TripFormValues>(key: K, value: TripFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit({ ...values, destination: values.destination.trim() });
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-2xl border border-[#ddd2c0] bg-[#fffaf3] p-5">
      <h2 className="font-serif text-3xl font-medium tracking-[-0.03em]">Datos del viaje</h2>
      <p className="mt-2 max-w-[42ch] text-[15px] leading-6 text-[#4e463c]">
        El orquestador pide clima y actividades, calcula el costo y, si se pasa, recorta hasta dos veces.
      </p>

      <div className="mt-5 space-y-4">
        <label className="block text-sm font-semibold" htmlFor="destination">
          Destino
          <input
            id="destination"
            name="destination"
            required
            minLength={2}
            maxLength={120}
            disabled={loading}
            autoComplete="off"
            value={values.destination}
            onChange={(event) => update("destination", event.target.value)}
            className="mt-1 w-full rounded-xl border border-[#ddd2c0] bg-white px-3 py-2.5 disabled:opacity-60"
          />
        </label>

        <div className="grid grid-cols-2 gap-3">
          <label className="block text-sm font-semibold" htmlFor="days">
            Días
            <input
              id="days"
              name="days"
              type="number"
              required
              min={1}
              max={21}
              disabled={loading}
              value={values.days}
              onChange={(event) => update("days", Number(event.target.value))}
              className="mt-1 w-full rounded-xl border border-[#ddd2c0] bg-white px-3 py-2.5 disabled:opacity-60"
            />
          </label>
          <label className="block text-sm font-semibold" htmlFor="travelers">
            Personas
            <input
              id="travelers"
              name="travelers"
              type="number"
              required
              min={1}
              max={12}
              disabled={loading}
              value={values.travelers}
              onChange={(event) => update("travelers", Number(event.target.value))}
              className="mt-1 w-full rounded-xl border border-[#ddd2c0] bg-white px-3 py-2.5 disabled:opacity-60"
            />
          </label>
        </div>

        <label className="block text-sm font-semibold" htmlFor="budget">
          Presupuesto máximo del grupo, en USD
          <input
            id="budget"
            name="max_budget_usd"
            type="number"
            required
            min={0}
            step="0.01"
            disabled={loading}
            value={values.max_budget_usd}
            onChange={(event) => update("max_budget_usd", Number(event.target.value))}
            className="mt-1 w-full rounded-xl border border-[#ddd2c0] bg-white px-3 py-2.5 tabular-nums disabled:opacity-60"
          />
        </label>

        <fieldset className="space-y-2" disabled={loading}>
          <legend className="text-sm font-semibold">Estilo de viaje</legend>
          {styles.map((style) => {
            const selected = values.travel_style === style.id;
            return (
              <label
                key={style.id}
                className={`trip-style-option block cursor-pointer rounded-xl border px-3 py-2 transition-colors duration-150 ${
                  selected ? "border-[#1f6b4a] bg-[#e7f3ec]" : "border-[#ddd2c0] bg-white"
                }`}
              >
                <input
                  className="mr-2 accent-[#1f6b4a]"
                  type="radio"
                  name="travel_style"
                  value={style.id}
                  checked={selected}
                  onChange={() => update("travel_style", style.id)}
                />
                <span className="font-semibold">{style.title}</span>
                <span className="mt-1 block pl-6 text-sm text-[#4e463c]">{style.detail}</span>
              </label>
            );
          })}
        </fieldset>
      </div>

      <motion.button
        type="submit"
        disabled={loading}
        whileHover={reducedMotion || loading ? undefined : { transform: "scale(1.01)" }}
        whileTap={reducedMotion || loading ? undefined : { transform: "scale(0.98)" }}
        transition={pressTransition}
        className="mt-5 w-full rounded-xl bg-[#1f6b4a] px-4 py-3 font-semibold text-white disabled:opacity-60"
      >
        {loading ? "Consultando clima, rutas y presupuesto…" : "Armar itinerario"}
      </motion.button>
    </form>
  );
}
