type IconProps = { className?: string };

const stroke = {
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.6,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
};

export function SunIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="3.5" {...stroke} />
      <path d="M12 3.5v2.2M12 18.3v2.2M3.5 12h2.2M18.3 12h2.2M6 6l1.6 1.6M16.4 16.4 18 18M18 6l-1.6 1.6M7.6 16.4 6 18" {...stroke} />
    </svg>
  );
}

export function CloudIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M7.5 17.5h9a3.5 3.5 0 0 0 .4-7 5 5 0 0 0-9.6-1.2A3.2 3.2 0 0 0 7.5 17.5Z" {...stroke} />
    </svg>
  );
}

export function RainIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M7.5 14.5h9a3.5 3.5 0 0 0 .4-7 5 5 0 0 0-9.6-1.2A3.2 3.2 0 0 0 7.5 14.5Z" {...stroke} />
      <path d="M9 17.5 8 20M12.5 17.5 11.5 20M16 17.5 15 20" {...stroke} />
    </svg>
  );
}

export function SnowIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M12 4v16M6 8l12 8M18 8 6 16" {...stroke} />
    </svg>
  );
}
