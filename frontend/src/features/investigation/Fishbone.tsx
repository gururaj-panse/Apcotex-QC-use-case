import type { Cause } from '../../domain/types';

export function Fishbone({ causes }: { causes: Cause[] }) {
  if (!causes.length) return null;
  return (
    <div className="fishbone-scroll">
      <svg
        className="fishbone"
        viewBox="0 0 800 250"
        role="img"
        aria-label="Fishbone overview of recorded causes. Full cause descriptions and evidence follow below."
      >
        <path d="M20 125 H640" stroke="#1764b0" strokeWidth="3" />
        {causes.slice(0, 6).map((cause, i) => {
          const x = 85 + Math.floor(i / 2) * 180;
          const top = i % 2 === 0;
          return (
            <g key={cause.id}>
              <path d={`M${x} ${top ? 45 : 205} L${x + 75} 125`} stroke="#85a8c7" strokeWidth="2" />
              <text x={x - 20} y={top ? 26 : 229} fontSize="14" fill="#284c6c">
                Cause {i + 1}: {cause.description.slice(0, 19)}
                {cause.description.length > 19 ? '…' : ''}
              </text>
              <text x={x - 20} y={top ? 44 : 247} fontSize="12" fill="#63758a">
                {cause.status}
              </text>
              <title>
                {cause.description} — {cause.status}
              </title>
            </g>
          );
        })}
        <rect x="640" y="96" width="150" height="58" rx="8" fill="#eaf3fc" stroke="#b9d4ec" />
        <text x="715" y="121" textAnchor="middle" fontSize="14" fill="#284c6c">
          Reported defect
        </text>
        <text x="715" y="140" textAnchor="middle" fontSize="12" fill="#63758a">
          Customer observation
        </text>
      </svg>
    </div>
  );
}
