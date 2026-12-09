/**
 * MilkShield brand marks and illustrations — inline SVG, no external assets, so they
 * work offline in the PWA and scale cleanly on any screen.
 */

export function LogoMark({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true">
      <path
        d="M24 3 6 9.5v12.2C6 33.4 13.7 42 24 45c10.3-3 18-11.6 18-23.3V9.5L24 3Z"
        fill="#23412C"
      />
      <path
        d="M24 13c-4.4 5.6-7.2 9.8-7.2 13.4a7.2 7.2 0 0 0 14.4 0C31.2 22.8 28.4 18.6 24 13Z"
        fill="#F4EFE4"
      />
      <circle cx="24" cy="27" r="2.6" fill="#D89B2B" />
    </svg>
  );
}

/** Small illustration of maize kernels for empty states. */
export function KernelsIllustration({ className = "h-20 w-20" }: { className?: string }) {
  const kernels: Array<[number, number, number, boolean]> = [
    [30, 34, -20, false],
    [54, 28, 15, false],
    [76, 40, -8, true],
    [40, 58, 25, false],
    [64, 62, -15, false],
  ];
  return (
    <svg viewBox="0 0 110 96" className={className} aria-hidden="true">
      <ellipse cx="55" cy="84" rx="44" ry="7" fill="#e2e8f0" />
      {kernels.map(([x, y, rot, bad], index) => (
        <g key={index} transform={`translate(${x} ${y}) rotate(${rot})`}>
          <path
            d="M0-14c9 0 13 8 12 16-1 9-6 14-12 14S-11 11-12 2C-13-6-9-14 0-14Z"
            fill={bad ? "#a16207" : "#fcd34d"}
            stroke="#b45309"
            strokeWidth="2"
          />
          {bad && <circle cx="2" cy="2" r="4" fill="#3f6212" opacity="0.8" />}
          <path d="M-3-8c-3 4-3 9 0 12" stroke="#fffbeb" strokeWidth="2" fill="none" strokeLinecap="round" />
        </g>
      ))}
      <rect x="62" y="22" width="30" height="34" rx="6" fill="none" stroke="#ef4444" strokeWidth="2.5" strokeDasharray="5 3" />
    </svg>
  );
}

/** Round step badge icons for Snap / Sense / Speak. */
export function StepIcon({ step, className = "h-12 w-12" }: { step: "snap" | "sense" | "speak"; className?: string }) {
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true">
      <circle cx="24" cy="24" r="23" fill="#F4EFE4" stroke="#CEC3AF" strokeWidth="1.5" />
      {step === "snap" && (
        <g fill="none" stroke="#23412C" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
          <rect x="12" y="16" width="24" height="18" rx="4" />
          <path d="M19 16l2-3h6l2 3" />
          <circle cx="24" cy="25" r="5" />
        </g>
      )}
      {step === "sense" && (
        <g fill="none" stroke="#23412C" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
          <path d="M15 28a7 7 0 0 1 1-14 9 9 0 0 1 17 3 5.5 5.5 0 0 1-1 11Z" />
          <path d="M19 33l-2 4M25 33l-2 4M31 33l-2 4" />
        </g>
      )}
      {step === "speak" && (
        <g fill="none" stroke="#23412C" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
          <path d="M13 21h5l7-6v18l-7-6h-5Z" fill="#D89B2B" />
          <path d="M30 19a7 7 0 0 1 0 10M34 15a12 12 0 0 1 0 18" />
        </g>
      )}
    </svg>
  );
}
