export default function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#1d2340" stroke="#8c9eff" strokeOpacity="0.5" />
      {[7, 12.5, 18, 23.5].map((y) =>
        [6.5, 10.5].map((x) => <circle key={`${x}-${y}`} cx={x} cy={y} r="1.5" fill="#8f96b8" />)
      )}
      <path d="M13 7.5 L20 15.25 M13 12.5 L20 15.5 M13 18 L20 16.5 M13 23.5 L20 16.75" stroke="#8c9eff" strokeWidth="1.4" strokeLinecap="round" fill="none" />
      <circle cx="23.5" cy="16" r="3.6" fill="#5ee6c3" />
    </svg>
  );
}
