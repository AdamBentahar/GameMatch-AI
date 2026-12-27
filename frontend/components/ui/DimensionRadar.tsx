'use client';

import React, { useState } from 'react';
import { TasteProfileDimension } from '@/lib/types';

interface DimensionRadarProps {
  dimensions: TasteProfileDimension[];
  comparisonVector?: Record<string, number>;
  comparisonTitle?: string;
  size?: number;
}

export function DimensionRadar({
  dimensions,
  comparisonVector,
  comparisonTitle = 'Selected Game',
  size = 360,
}: DimensionRadarProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  const center = size / 2;
  const radius = size * 0.38;
  const numDimensions = dimensions.length || 11;

  if (dimensions.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-zinc-500 text-sm">
        No dimension data available.
      </div>
    );
  }

  // Calculate coordinates on the radar for a given score [0.0, 1.0]
  const getCoordinates = (index: number, value: number) => {
    const angle = (Math.PI * 2 * index) / numDimensions - Math.PI / 2;
    const r = radius * Math.max(0.08, Math.min(1.0, value));
    const x = center + r * Math.cos(angle);
    const y = center + r * Math.sin(angle);
    return { x, y, angle };
  };

  // Build User SVG Polygon path
  const userPoints = dimensions.map((dim, i) => {
    const coords = getCoordinates(i, dim.score);
    return `${coords.x},${coords.y}`;
  }).join(' ');

  // Build Comparison Game SVG Polygon path if provided
  const comparisonPoints = comparisonVector
    ? dimensions.map((dim, i) => {
        const val = comparisonVector[dim.dimension_key] ?? 0.5;
        const coords = getCoordinates(i, val);
        return `${coords.x},${coords.y}`;
      }).join(' ')
    : null;

  // Background Web Grid levels: 0.25, 0.50, 0.75, 1.0
  const gridLevels = [0.25, 0.5, 0.75, 1.0];

  return (
    <div className="flex flex-col items-center relative">
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="overflow-visible"
        >
          <defs>
            <linearGradient id="userRadarGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#6366f1" stopOpacity="0.45" />
              <stop offset="100%" stopColor="#06b6d4" stopOpacity="0.2" />
            </linearGradient>
            <linearGradient id="gameRadarGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#10b981" stopOpacity="0.3" />
              <stop offset="100%" stopColor="#22d3ee" stopOpacity="0.15" />
            </linearGradient>
          </defs>

          {/* Web concentric polygon rings */}
          {gridLevels.map((level) => {
            const ringPoints = dimensions.map((_, i) => {
              const coords = getCoordinates(i, level);
              return `${coords.x},${coords.y}`;
            }).join(' ');

            return (
              <polygon
                key={level}
                points={ringPoints}
                className={`fill-none stroke-zinc-800/80 ${level === 0.5 ? 'stroke-zinc-700 stroke-dashed' : ''}`}
                strokeWidth={level === 1.0 ? '1.5' : '1'}
              />
            );
          })}

          {/* Radial Spokes from center */}
          {dimensions.map((_, i) => {
            const end = getCoordinates(i, 1.0);
            return (
              <line
                key={i}
                x1={center}
                y1={center}
                x2={end.x}
                y2={end.y}
                className="stroke-zinc-800/80"
                strokeWidth="1"
              />
            );
          })}

          {/* Comparison Game Polygon (if provided) */}
          {comparisonPoints && (
            <polygon
              points={comparisonPoints}
              fill="url(#gameRadarGrad)"
              className="stroke-emerald-400/80 transition-all duration-300"
              strokeWidth="2"
              strokeDasharray="4 3"
            />
          )}

          {/* User Taste Profile Polygon */}
          <polygon
            points={userPoints}
            fill="url(#userRadarGrad)"
            className="stroke-indigo-400 transition-all duration-300 filter drop-shadow-[0_0_8px_rgba(99,102,241,0.5)]"
            strokeWidth="2.5"
          />

          {/* Dimension Vertex Points & Interactive Labels */}
          {dimensions.map((dim, i) => {
            const userCoord = getCoordinates(i, dim.score);
            const labelCoord = getCoordinates(i, 1.22);
            const isHovered = hoveredIndex === i;

            return (
              <g
                key={dim.dimension_key}
                className="cursor-pointer group"
                onMouseEnter={() => setHoveredIndex(i)}
                onMouseLeave={() => setHoveredIndex(null)}
              >
                {/* User Vertex dot */}
                <circle
                  cx={userCoord.x}
                  cy={userCoord.y}
                  r={isHovered ? 6 : 4}
                  className="fill-indigo-400 stroke-zinc-950 transition-all duration-200"
                  strokeWidth="2"
                />

                {/* Comparison Vertex dot */}
                {comparisonVector && (
                  <circle
                    cx={getCoordinates(i, comparisonVector[dim.dimension_key] ?? 0.5).x}
                    cy={getCoordinates(i, comparisonVector[dim.dimension_key] ?? 0.5).y}
                    r={3.5}
                    className="fill-emerald-400 stroke-zinc-950"
                    strokeWidth="1.5"
                  />
                )}

                {/* Outer Label */}
                <text
                  x={labelCoord.x}
                  y={labelCoord.y}
                  textAnchor="middle"
                  dominantBaseline="middle"
                  className={`text-[10px] font-semibold transition-colors duration-150 ${
                    isHovered ? 'fill-indigo-300 font-bold' : 'fill-zinc-400'
                  }`}
                >
                  {dim.display_name}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Hover Tooltip Card */}
        {hoveredIndex !== null && dimensions[hoveredIndex] && (
          <div className="absolute top-2 left-1/2 -translate-x-1/2 px-3 py-2 rounded-lg bg-card/95 border border-indigo-500/40 text-xs shadow-xl backdrop-blur-md z-20 pointer-events-none text-center min-w-[200px]">
            <div className="font-bold text-white mb-0.5">
              {dimensions[hoveredIndex].display_name}
            </div>
            <div className="text-indigo-400 font-bold mb-1">
              Your Affinity: {Math.round(dimensions[hoveredIndex].score * 100)}%
            </div>
            {comparisonVector && (
              <div className="text-emerald-400 font-medium">
                {comparisonTitle}: {Math.round((comparisonVector[dimensions[hoveredIndex].dimension_key] ?? 0.5) * 100)}%
              </div>
            )}
            <p className="text-[10px] text-zinc-400 mt-1">
              {dimensions[hoveredIndex].description}
            </p>
          </div>
        )}
      </div>

      {/* Legend */}
      <div className="flex items-center gap-6 mt-3 text-xs">
        <div className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full bg-indigo-500 shadow-glow" />
          <span className="text-zinc-300 font-medium">Your Taste Profile</span>
        </div>
        {comparisonVector && (
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-emerald-400 border border-dashed border-emerald-300" />
            <span className="text-zinc-300 font-medium">{comparisonTitle}</span>
          </div>
        )}
      </div>
    </div>
  );
}
