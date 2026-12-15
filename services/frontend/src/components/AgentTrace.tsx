import { motion, useReducedMotion } from "motion/react";
import { agentLabels, stepLabels } from "../format";
import { enterTransition, fadeSlideUp, staggerChildDelay } from "../motionPresets";
import type { TraceStep } from "../types";

type AgentTraceProps = {
  trace: TraceStep[];
  pending: boolean;
};

export function AgentTrace({ trace, pending }: AgentTraceProps) {
  const reducedMotion = useReducedMotion() ?? false;

  return (
    <section className="rounded-2xl border border-[#ddd2c0] bg-[#fffaf3] p-5" aria-busy={pending}>
      <h2 className="font-serif text-3xl font-medium tracking-[-0.03em]">Qué hizo cada agente</h2>
      {pending ? (
        <p className="mt-3 text-[15px] text-[#4e463c]">
          Primero el clima y las rutas. Después el presupuesto, con un ajuste si el total no cabe.
        </p>
      ) : null}
      <ol className="mt-4 space-y-4">
        {trace.map((step, index) => (
          <motion.li
            key={`${step.agent_id}-${step.step}-${step.iteration}-${index}`}
            className="grid grid-cols-[1.25rem_1fr] gap-3"
            initial={reducedMotion ? false : "hidden"}
            animate="visible"
            variants={fadeSlideUp}
            transition={{
              ...enterTransition(reducedMotion, 0.22),
              delay: staggerChildDelay(index, reducedMotion),
            }}
          >
            <span className="mt-1.5 h-2.5 w-2.5 rounded-full bg-[#1f6b4a]" />
            <div>
              <p className="font-semibold">
                {agentLabels[step.agent_id] ?? step.agent_id}
                <span className="font-normal text-[#4e463c]"> · {stepLabels[step.step] ?? step.step}</span>
              </p>
              <p className="text-sm tabular-nums text-[#4e463c]">
                {step.latency_ms} ms · iteración {step.iteration}
              </p>
              <p className="text-sm">{step.validations.join(" · ")}</p>
            </div>
          </motion.li>
        ))}
      </ol>
    </section>
  );
}