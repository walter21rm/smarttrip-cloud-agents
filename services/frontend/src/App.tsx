import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { createPlan } from "./api";
import { AgentTrace } from "./components/AgentTrace";
import { CostSummary } from "./components/CostSummary";
import { Itinerary } from "./components/Itinerary";
import { TripForm } from "./components/TripForm";
import { enterTransition, fadeIn, fadeSlideUp } from "./motionPresets";
import type { FinalPlan, TripFormValues } from "./types";

export function App() {
  const [plan, setPlan] = useState<FinalPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const reducedMotion = useReducedMotion() ?? false;

  async function handleSubmit(values: TripFormValues) {
    setLoading(true);
    setError(null);
    setPlan(null);
    try {
      setPlan(await createPlan(values));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "No se pudo armar el itinerario. Revisa los datos e inténtalo otra vez.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto grid max-w-6xl gap-8 px-4 py-8 lg:grid-cols-[22rem_minmax(0,1fr)] lg:px-6">
      <div>
        <h1 className="font-serif text-5xl font-medium leading-none tracking-[-0.03em]">SmartTrip</h1>
        <p className="mt-3 max-w-[28ch] text-[17px] leading-7 text-[#4e463c]">
          Un itinerario con clima, actividades y un costo que no se pasa de lo que puedes gastar.
        </p>
        <div className="mt-6">
          <TripForm loading={loading} onSubmit={handleSubmit} />
        </div>
      </div>
      <section className="space-y-4" aria-live="polite">
        {!loading && !plan && !error ? (
          <p className="rounded-2xl border border-dashed border-[#cbbfaa] px-5 py-8 text-[#4e463c]">
            Aquí verás el costo del grupo, la traza de cada agente y el plan día por día.
          </p>
        ) : null}
        <AnimatePresence mode="wait">
          {loading ? (
            <motion.div
              key="trace-pending"
              initial={reducedMotion ? false : "hidden"}
              animate="visible"
              exit={reducedMotion ? undefined : "hidden"}
              variants={fadeIn}
              transition={enterTransition(reducedMotion)}
            >
              <AgentTrace trace={[]} pending />
            </motion.div>
          ) : null}
          {!loading && error ? (
            <motion.p
              key="error"
              role="alert"
              className="rounded-2xl border border-[#8c3b28] bg-[#f8ebe6] p-4 text-[#8c3b28]"
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={reducedMotion ? undefined : { opacity: 0 }}
              transition={enterTransition(reducedMotion, 0.18)}
            >
              {error} Si el dato está mal, corrígelo en el formulario y vuelve a enviarlo.
            </motion.p>
          ) : null}
          {!loading && plan ? (
            <motion.div
              key={`plan-${plan.plan_id}`}
              className="space-y-4"
              initial={reducedMotion ? false : "hidden"}
              animate="visible"
              exit={reducedMotion ? undefined : "hidden"}
              variants={fadeSlideUp}
              transition={enterTransition(reducedMotion, 0.26)}
            >
              <CostSummary plan={plan} />
              <AgentTrace trace={plan.trace} pending={false} />
              <Itinerary days={plan.itinerary} />
            </motion.div>
          ) : null}
        </AnimatePresence>
      </section>
    </main>
  );
}