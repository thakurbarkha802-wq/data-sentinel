import React from 'react';

/**
 * SVG circular ring score gauge.
 * - Green ≥ 80, Amber 60–79, Red < 60
 * - Dashed ring when score is null (validity unconstrained)
 */
function getColor(score) {
  if (score === null || score === undefined) return '#6366f1'; // indigo for N/A
  if (score >= 80) return '#10b981'; // emerald
  if (score >= 60) return '#f59e0b'; // amber
  return '#f43f5e';                   // rose
}

export default function ScoreCard({ label, score, subtitle }) {
  const SIZE = 110;
  const STROKE = 8;
  const R = (SIZE - STROKE) / 2;
  const CIRC = 2 * Math.PI * R;
  const isNull = score === null || score === undefined;
  const pct = isNull ? 0 : Math.min(100, Math.max(0, score));
  const offset = CIRC - (pct / 100) * CIRC;
  const color = getColor(score);

  return (
    <div className="glass-card p-5 flex flex-col items-center gap-3 hover:bg-white/8 transition-colors">
      {/* Circular gauge */}
      <div className="relative" style={{ width: SIZE, height: SIZE }}>
        <svg width={SIZE} height={SIZE} className="-rotate-90">
          <defs>
            <filter id={`glow-${label}`} x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="3" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          {/* Track */}
          <circle
            cx={SIZE / 2}
            cy={SIZE / 2}
            r={R}
            fill="none"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth={STROKE}
          />
          {/* Progress / dashed for null */}
          <circle
            cx={SIZE / 2}
            cy={SIZE / 2}
            r={R}
            fill="none"
            stroke={color}
            strokeWidth={STROKE}
            strokeLinecap="round"
            strokeDasharray={isNull ? `${CIRC * 0.15} ${CIRC * 0.085}` : `${CIRC - offset} ${CIRC}`}
            strokeDashoffset={isNull ? 0 : 0}
            filter={`url(#glow-${label})`}
            opacity={isNull ? 0.5 : 1}
            style={{ transition: 'stroke-dasharray 0.6s ease' }}
          />
        </svg>
        {/* Center score text */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span
            className="font-mono font-bold leading-none"
            style={{ fontSize: 22, color }}
          >
            {isNull ? 'N/A' : `${pct.toFixed(0)}`}
          </span>
          {!isNull && <span className="text-white/30 text-xs font-mono">%</span>}
        </div>
      </div>

      {/* Label */}
      <div className="text-center">
        <div className="score-label">{label}</div>
        {subtitle && <div className="text-xs text-white/35 mt-0.5">{subtitle}</div>}
      </div>
    </div>
  );
}
