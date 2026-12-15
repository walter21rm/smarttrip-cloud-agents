import type { Transition } from "motion/react";

/** Curvas y variantes compartidas (paquete `motion`, no npm motion-sight). */
export const EASE_OUT = [0.23, 1, 0.32, 1] as [number, number, number, number];

export const fadeSlideUp = {
  hidden: { opacity: 0, transform: "translateY(8px) scale(0.98)" },
  visible: { opacity: 1, transform: "translateY(0px) scale(1)" },
};

export const fadeIn = {
  hidden: { opacity: 0 },
  visible: { opacity: 1 },
};

export function enterTransition(reduced: boolean, duration = 0.22): Transition {
  return {
    duration: reduced ? 0.12 : duration,
    ease: EASE_OUT,
  };
}

/** Retrasos cortos y no uniformes para listas (choreograph). */
export function staggerChildDelay(index: number, reduced: boolean): number {
  if (reduced) return 0;
  const delays = [0, 0.04, 0.07, 0.11, 0.14, 0.18, 0.21, 0.24];
  return delays[index] ?? 0.08 * index;
}

export const pressTransition: Transition = { duration: 0.16, ease: EASE_OUT };