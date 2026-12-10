"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { prefersReducedMotion } from "@/components/effects/motion";

interface RevealProps {
  children: ReactNode;
  className?: string;
  /** Stagger in milliseconds, for items in a row. */
  delay?: number;
}

/**
 * Fades its content up once it scrolls into view. Content is fully visible without
 * JavaScript or with reduced motion: the hidden state is only added after mount.
 */
export default function Reveal({ children, className = "", delay = 0 }: RevealProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element || prefersReducedMotion() || typeof IntersectionObserver === "undefined") return;
    const rect = element.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.9) return; // already on screen: leave it alone
    element.style.transitionDelay = `${delay}ms`;
    element.classList.add("ms-reveal");
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            element.classList.add("ms-reveal-in");
            observer.disconnect();
          }
        }
      },
      { rootMargin: "0px 0px -8% 0px" }
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [delay]);

  return (
    <div ref={ref} className={className}>
      {children}
    </div>
  );
}
