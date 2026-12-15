import { motion, useReducedMotion } from "motion/react";
import { money, weatherLabels } from "../format";
import { enterTransition, fadeSlideUp, staggerChildDelay } from "../motionPresets";
import type { DayPlan } from "../types";
import { CloudIcon, RainIcon, SnowIcon, SunIcon } from "./Icons";

type ItineraryProps = {
  days: DayPlan[];
};

function WeatherMark({ condition }: { condition: DayPlan["weather"]["condition"] }) {
  const className = "h-5 w-5";
  if (condition === "rain" || condition === "storm") return <RainIcon className={className} />;
  if (condition === "snow") return <SnowIcon className={className} />;
  if (condition === "clouds") return <CloudIcon className={className} />;
  return <SunIcon className={className} />;
}

export function Itinerary({ days }: ItineraryProps) {
  const reducedMotion = useReducedMotion() ?? false;

  return (
    <section>
      <h2 className="font-serif text-3xl font-medium tracking-[-0.03em]">Día por día</h2>
      <div className="mt-4 space-y-4">
        {days.map((day, index) => (
          <motion.article
            key={day.day}
            className="rounded-2xl border border-[#ddd2c0] bg-[#fffaf3] p-4"
            initial={reducedMotion ? false : "hidden"}
            animate="visible"
            variants={fadeSlideUp}
            transition={{
              ...enterTransition(reducedMotion, 0.24),
              delay: staggerChildDelay(index, reducedMotion),
            }}
          >
            <header className="flex items-center justify-between gap-3">
              <h3 className="font-serif text-2xl font-medium">Día {day.day}</h3>
              <p className="flex items-center gap-2 text-sm text-[#4e463c]">
                <WeatherMark condition={day.weather.condition} />
                <span>
                  {weatherLabels[day.weather.condition]} · {day.weather.temp_c} °C ·{" "}
                  {Math.round(day.weather.precipitation_probability * 100)}% de lluvia
                </span>
              </p>
            </header>
            {day.activities.length === 0 ? (
              <p className="mt-3 text-sm">Este día quedó sin actividades de pago para respetar el tope.</p>
            ) : (
              <ul className="mt-3 divide-y divide-[#1c1915]/10">
                {day.activities.map((activity) => (
                  <li key={`${activity.day}-${activity.name}`} className="flex items-start justify-between gap-4 py-2 text-sm">
                    <span>
                      {activity.name}
                      <span className="block text-[#4e463c]">
                        {activity.indoor ? "Interior" : "Al aire libre"} · {activity.category}
                      </span>
                    </span>
                    <span className="shrink-0 tabular-nums">{money(activity.estimated_cost_usd)} por persona</span>
                  </li>
                ))}
              </ul>
            )}
            <dl className="mt-3 grid gap-1 text-sm sm:grid-cols-5">
              <div>
                <dt className="text-[#4e463c]">Alojamiento</dt>
                <dd className="tabular-nums">{money(day.costs.lodging)}</dd>
              </div>
              <div>
                <dt className="text-[#4e463c]">Comida</dt>
                <dd className="tabular-nums">{money(day.costs.food)}</dd>
              </div>
              <div>
                <dt className="text-[#4e463c]">Transporte</dt>
                <dd className="tabular-nums">{money(day.costs.local_transport)}</dd>
              </div>
              <div>
                <dt className="text-[#4e463c]">Actividades</dt>
                <dd className="tabular-nums">{money(day.costs.activities)}</dd>
              </div>
              <div>
                <dt className="text-[#4e463c]">Subtotal</dt>
                <dd className="tabular-nums font-semibold">{money(day.costs.subtotal)}</dd>
              </div>
            </dl>
          </motion.article>
        ))}
      </div>
    </section>
  );
}