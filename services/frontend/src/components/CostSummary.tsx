import { motion, useReducedMotion } from "motion/react";
import { money } from "../format";
import { enterTransition, fadeSlideUp, staggerChildDelay } from "../motionPresets";
import type { FinalPlan } from "../types";

type CostSummaryProps = {
  plan: FinalPlan;
};

const rows = [
  ["lodging", "Alojamiento"],
  ["food", "Alimentación"],
  ["local_transport", "Transporte local"],
  ["activities", "Actividades"],
] as const;

export function CostSummary({ plan }: CostSummaryProps) {
  const reducedMotion = useReducedMotion() ?? false;
  const approved = plan.status === "approved";
  return (
    <motion.section
      className={`rounded-2xl border p-5 ${approved ? "border-[#1f6b4a] bg-[#e7f3ec]" : "border-[#8c3b28] bg-[#f8ebe6]"}`}
      initial={reducedMotion ? false : "hidden"}
      animate="visible"
      variants={fadeSlideUp}
      transition={enterTransition(reducedMotion, 0.24)}
    >
      <h2 className="font-serif text-3xl font-medium tracking-[-0.03em]">
        {approved ? "El plan cabe en el presupuesto" : "El plan no cabe en el presupuesto"}
      </h2>
      <p className="mt-2 text-lg tabular-nums">
        {money(plan.cost_summary.total_cost)} de {money(plan.cost_summary.max_budget_usd)}
      </p>
      {plan.rejection_reason ? <p className="mt-2 max-w-[62ch] text-[#8c3b28]">{plan.rejection_reason}</p> : null}
      <dl className="mt-4 grid gap-2 sm:grid-cols-2">
        {rows.map(([key, label], index) => (
          <motion.div
            key={key}
            className="flex items-baseline justify-between gap-3 border-b border-[#1c1915]/10 pb-1"
            initial={reducedMotion ? false : { opacity: 0, transform: "translateY(6px)" }}
            animate={{ opacity: 1, transform: "translateY(0px)" }}
            transition={{ ...enterTransition(reducedMotion, 0.2), delay: staggerChildDelay(index, reducedMotion) }}
          >
            <dt>{label}</dt>
            <dd className="tabular-nums font-semibold">{money(plan.cost_summary.breakdown[key])}</dd>
          </motion.div>
        ))}
      </dl>
      <p className="mt-3 text-sm text-[#4e463c]">
        Ajustes automáticos: {plan.adjustments}.{" "}
        {plan.fallback_used ? "Se usó el catálogo de respaldo porque faltó una API." : "Las actividades salieron de las APIs externas."}
      </p>
    </motion.section>
  );
}