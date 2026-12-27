import React from 'react';

interface ScoreBadgeProps {
  score: number; // 0 - 100
  confidence?: number; // 0.0 - 1.0
  confidenceLabel?: string;
  size?: 'sm' | 'md' | 'lg' | 'hero';
  showLabel?: boolean;
}

export function ScoreBadge({
  score,
  confidence,
  confidenceLabel,
  size = 'md',
  showLabel = true,
}: ScoreBadgeProps) {
  const roundedScore = Math.round(score);

  // Determine color scheme based on calibrated tiers (Section 13)
  let badgeColors = {
    bg: 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400',
    ring: 'stroke-emerald-400',
    label: 'Strong Match',
  };

  if (roundedScore >= 90) {
    badgeColors = {
      bg: 'bg-indigo-500/15 border-indigo-500/40 text-indigo-300',
      ring: 'stroke-indigo-400',
      label: 'Exceptional Match',
    };
  } else if (roundedScore >= 80) {
    badgeColors = {
      bg: 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300',
      ring: 'stroke-emerald-400',
      label: 'Strong Match',
    };
  } else if (roundedScore >= 70) {
    badgeColors = {
      bg: 'bg-cyan-500/15 border-cyan-500/30 text-cyan-300',
      ring: 'stroke-cyan-400',
      label: 'Good Match',
    };
  } else if (roundedScore >= 60) {
    badgeColors = {
      bg: 'bg-zinc-800/80 border-zinc-700/60 text-zinc-300',
      ring: 'stroke-zinc-400',
      label: 'Moderate Match',
    };
  } else {
    badgeColors = {
      bg: 'bg-amber-500/10 border-amber-500/30 text-amber-400',
      ring: 'stroke-amber-400',
      label: 'Exploratory Match',
    };
  }

  if (size === 'sm') {
    return (
      <div className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold ${badgeColors.bg}`}>
        <span className="font-bold tracking-tight">{roundedScore}%</span>
        {showLabel && <span className="opacity-80">Match</span>}
      </div>
    );
  }

  if (size === 'hero') {
    const radius = 42;
    const circumference = 2 * Math.PI * radius;
    const strokeDashoffset = circumference - (roundedScore / 100) * circumference;

    return (
      <div className="flex flex-col items-center justify-center p-6 rounded-2xl bg-card border border-border/80 shadow-card relative overflow-hidden group">
        <div className="relative w-28 h-28 flex items-center justify-center">
          <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
            <circle
              cx="50"
              cy="50"
              r={radius}
              className="stroke-zinc-800 fill-none"
              strokeWidth="8"
            />
            <circle
              cx="50"
              cy="50"
              r={radius}
              className={`${badgeColors.ring} fill-none transition-all duration-1000 ease-out`}
              strokeWidth="8"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-3xl font-black tracking-tight text-white">{roundedScore}%</span>
            <span className="text-[10px] uppercase font-bold text-zinc-400 tracking-wider">MATCH</span>
          </div>
        </div>

        {confidenceLabel && (
          <div className="mt-3 flex items-center gap-1.5 text-xs font-medium text-zinc-400">
            <span className="w-2 h-2 rounded-full bg-indigo-400" />
            <span>{confidenceLabel} Confidence</span>
          </div>
        )}
      </div>
    );
  }

  // Default 'md' & 'lg'
  return (
    <div
      className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border ${badgeColors.bg} shadow-sm`}
    >
      <div className="flex items-baseline gap-0.5">
        <span className="text-lg font-black tracking-tight text-white">{roundedScore}%</span>
      </div>
      {showLabel && (
        <div className="flex flex-col text-left leading-tight">
          <span className="text-[11px] font-bold uppercase tracking-wider text-white/90">
            {badgeColors.label}
          </span>
          {confidenceLabel && (
            <span className="text-[9px] text-zinc-400 font-medium">
              {confidenceLabel} Conf.
            </span>
          )}
        </div>
      )}
    </div>
  );
}
