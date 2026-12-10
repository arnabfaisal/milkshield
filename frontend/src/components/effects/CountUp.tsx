"use client";

import { useEffect, useState } from "react";
import { prefersReducedMotion } from "@/components/effects/motion";

interface CountUpProps {
  value: number;
  format: (value: number) => string;
  durationMs?: number;
}

/** Counts from 0 to `value` once; renders the final value directly when motion is reduced. */
export default function CountUp({ value, format, durationMs = 1100 }: CountUpProps) {
  const [shown, setShown] = useState(value);

  useEffect(() => {
    if (prefersReducedMotion() || !Number.isFinite(value) || value === 0) {
      setShown(value);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      setShown(t >= 1 ? value : value * eased);
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    setShown(0);
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, durationMs]);

  return (
    <>
      <span aria-hidden="true">{format(shown)}</span>
      <span className="sr-only">{format(value)}</span>
    </>
  );
}
