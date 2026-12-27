'use client';

import React, { useState } from 'react';
import { Star, ChevronDown, ChevronUp } from 'lucide-react';

interface StarRatingProps {
  initialRating?: number;
  initialDimensionRatings?: Record<string, number>;
  onRate?: (rating: number, dimensionRatings?: Record<string, number>) => void;
  size?: 'sm' | 'md' | 'lg';
  readonly?: boolean;
  showDimensionBreakdown?: boolean;
}

export function StarRating({
  initialRating = 0,
  initialDimensionRatings = {},
  onRate,
  size = 'md',
  readonly = false,
  showDimensionBreakdown = false,
}: StarRatingProps) {
  const [rating, setRating] = useState<number>(initialRating);
  const [hoverRating, setHoverRating] = useState<number>(0);
  const [dimensionRatings, setDimensionRatings] = useState<Record<string, number>>(initialDimensionRatings);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const starSizes = {
    sm: 'w-4 h-4',
    md: 'w-5 h-5',
    lg: 'w-7 h-7',
  };

  const handleStarClick = (value: number) => {
    if (readonly) return;
    setRating(value);
    if (onRate) {
      onRate(value, Object.keys(dimensionRatings).length > 0 ? dimensionRatings : undefined);
    }
  };

  const handleDimensionRating = (dimKey: string, val: number) => {
    const updated = { ...dimensionRatings, [dimKey]: val };
    setDimensionRatings(updated);
    if (onRate && rating > 0) {
      onRate(rating, updated);
    }
  };

  const activeValue = hoverRating || rating;

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-1">
        {[1, 2, 3, 4, 5].map((starValue) => {
          const isFilled = starValue <= activeValue;
          return (
            <button
              key={starValue}
              type="button"
              disabled={readonly}
              onClick={() => handleStarClick(starValue)}
              onMouseEnter={() => !readonly && setHoverRating(starValue)}
              onMouseLeave={() => !readonly && setHoverRating(0)}
              className={`p-0.5 transition-transform duration-150 ${
                readonly ? 'cursor-default' : 'cursor-pointer hover:scale-125 focus:outline-none'
              }`}
            >
              <Star
                className={`${starSizes[size]} transition-colors duration-150 ${
                  isFilled
                    ? 'fill-amber-400 text-amber-400 drop-shadow-[0_0_6px_rgba(251,191,36,0.5)]'
                    : 'text-zinc-600 fill-zinc-800/40 hover:text-zinc-400'
                }`}
              />
            </button>
          );
        })}

        {rating > 0 && (
          <span className="ml-2 text-xs font-bold text-amber-400/90">
            {rating.toFixed(1)}
          </span>
        )}

        {showDimensionBreakdown && !readonly && (
          <button
            type="button"
            onClick={() => setIsDrawerOpen(!isDrawerOpen)}
            className="ml-3 inline-flex items-center gap-1 text-[11px] text-zinc-400 hover:text-indigo-300 font-medium transition-colors"
          >
            <span>Fine-tune</span>
            {isDrawerOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          </button>
        )}
      </div>

      {/* Optional Fine-Grained Dimension Ratings Drawer */}
      {isDrawerOpen && (
        <div className="mt-2 p-3 rounded-xl bg-card border border-border/80 flex flex-col gap-2.5 text-xs animate-in fade-in duration-200">
          <p className="text-[11px] text-zinc-400 font-medium mb-1">
            Optional: Rate specific aspects to hyper-calibrate your taste profile
          </p>

          {[
            { key: 'narrative_depth', label: 'Story & Lore' },
            { key: 'combat_depth', label: 'Combat & Action' },
            { key: 'exploration_freedom', label: 'Exploration' },
            { key: 'challenge_difficulty', label: 'Difficulty' },
            { key: 'progression_crafting', label: 'Progression & Systems' },
          ].map((dim) => (
            <div key={dim.key} className="flex items-center justify-between gap-4">
              <span className="text-zinc-300 font-medium">{dim.label}</span>
              <div className="flex gap-1">
                {[1, 2, 3, 4, 5].map((val) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => handleDimensionRating(dim.key, val)}
                    className={`w-5 h-5 rounded text-[10px] font-bold transition-all ${
                      (dimensionRatings[dim.key] ?? 0) >= val
                        ? 'bg-indigo-600 text-white'
                        : 'bg-zinc-800 text-zinc-400 hover:bg-zinc-700'
                    }`}
                  >
                    {val}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
