'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { Sparkles, ArrowRight, ShieldCheck, Cpu, Compass, Layers, CheckCircle2, Star, Zap } from 'lucide-react';
import { ScoreBadge } from '@/components/ui/ScoreBadge';

export default function LandingPage() {
  const [sampleNarrative, setSampleNarrative] = useState(0.85);
  const [sampleCombat, setSampleCombat] = useState(0.75);

  // Dynamic preview match calculation for Cyberpunk (high narrative 0.91, high combat 0.82)
  const previewScore = Math.min(
    98,
    Math.round(40 + (sampleNarrative * 0.91 + sampleCombat * 0.82) * 35)
  );

  return (
    <div className="flex flex-col items-center">
      {/* Hero Section */}
      <section className="relative w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-20 pb-24 flex flex-col items-center text-center">
        {/* Glow ambient background */}
        <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[350px] bg-indigo-600/15 blur-[120px] rounded-full pointer-events-none -z-10" />

        {/* Feature Pill */}
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-xs font-semibold mb-6 shadow-sm">
          <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
          <span>Next-Gen Mathematical Recommendation Engine</span>
        </div>

        {/* Hero Title */}
        <h1 className="text-4xl sm:text-6xl lg:text-7xl font-black text-white tracking-tight max-w-4xl leading-[1.1]">
          Stop wasting hours on games you'll{' '}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 via-cyan-400 to-emerald-400">
            drop after 2 hours.
          </span>
        </h1>

        {/* Subtitle */}
        <p className="mt-6 text-base sm:text-xl text-zinc-400 max-w-2xl leading-relaxed">
          Tell us what you've played and how you felt. We calculate a{' '}
          <strong className="text-zinc-200">mathematical match percentage</strong> and deliver a{' '}
          <strong className="text-zinc-200">plain-English explanation</strong> before you spend your time and money.
        </p>

        {/* CTAs */}
        <div className="mt-10 flex flex-col sm:flex-row items-center gap-4">
          <Link
            href="/onboarding"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-8 py-4 rounded-2xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm shadow-md transition-all hover:scale-105"
          >
            <span>Calibrate Your Taste Profile</span>
            <ArrowRight className="w-4 h-4" />
          </Link>

          <Link
            href="/games/search"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-4 rounded-2xl bg-card border border-border/80 hover:border-indigo-500/40 text-zinc-300 hover:text-white font-semibold text-sm transition-all"
          >
            <Compass className="w-4 h-4" />
            <span>Browse Catalog</span>
          </Link>
        </div>

        {/* Core Architectural Promise Banner */}
        <div className="mt-16 w-full max-w-4xl p-4 rounded-2xl bg-zinc-900/60 border border-indigo-500/20 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
          <div className="flex items-center gap-3 text-left">
            <div className="w-8 h-8 rounded-xl bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shrink-0">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <div>
              <div className="font-bold text-white uppercase tracking-wider text-[11px]">
                Deterministic Engine ≠ Hallucinating AI
              </div>
              <div className="text-zinc-400 text-[11px]">
                Recommendations are calculated by pure 11-D vector mathematics. The LLM only explains the decision.
              </div>
            </div>
          </div>
          <span className="px-3 py-1 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-bold shrink-0">
            100% Verifiable & Pure
          </span>
        </div>
      </section>

      {/* Interactive Match Calculator Demo */}
      <section className="w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="p-8 md:p-12 rounded-3xl bg-card border border-border/80 relative overflow-hidden shadow-2xl">
          <div className="grid lg:grid-cols-2 gap-10 items-center">
            {/* Left controls */}
            <div className="flex flex-col gap-6">
              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-indigo-400">
                  Interactive Simulation
                </span>
                <h2 className="text-2xl sm:text-3xl font-black text-white tracking-tight mt-1">
                  Watch recommendations adapt in real time
                </h2>
                <p className="text-xs sm:text-sm text-zinc-400 mt-2">
                  Adjust your affinity sliders below to see how our deterministic cosine engine dynamically recalculates the match percentage for Cyberpunk 2077.
                </p>
              </div>

              {/* Slider 1: Narrative */}
              <div className="flex flex-col gap-2 p-4 rounded-2xl bg-zinc-900/70 border border-border/60">
                <div className="flex justify-between text-xs font-semibold">
                  <span className="text-zinc-300">Story & Lore Affinity</span>
                  <span className="text-indigo-400 font-bold">{Math.round(sampleNarrative * 100)}%</span>
                </div>
                <input
                  type="range"
                  min="0.1"
                  max="1.0"
                  step="0.05"
                  value={sampleNarrative}
                  onChange={(e) => setSampleNarrative(parseFloat(e.target.value))}
                  className="w-full accent-indigo-500 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-zinc-500">
                  <span>Minimal Story</span>
                  <span>Deep Narrative</span>
                </div>
              </div>

              {/* Slider 2: Combat */}
              <div className="flex flex-col gap-2 p-4 rounded-2xl bg-zinc-900/70 border border-border/60">
                <div className="flex justify-between text-xs font-semibold">
                  <span className="text-zinc-300">Combat & Action Depth</span>
                  <span className="text-cyan-400 font-bold">{Math.round(sampleCombat * 100)}%</span>
                </div>
                <input
                  type="range"
                  min="0.1"
                  max="1.0"
                  step="0.05"
                  value={sampleCombat}
                  onChange={(e) => setSampleCombat(parseFloat(e.target.value))}
                  className="w-full accent-cyan-500 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-zinc-500">
                  <span>Relaxed / Non-Combat</span>
                  <span>Intricate Action</span>
                </div>
              </div>
            </div>

            {/* Right: Live Reactive Game Card */}
            <div className="flex flex-col items-center justify-center p-6 rounded-2xl bg-zinc-950/80 border border-indigo-500/30 relative shadow-2xl">
              <div className="w-full flex items-start justify-between gap-4 mb-4">
                <div>
                  <span className="text-xs font-semibold text-indigo-400">Target Candidate</span>
                  <h3 className="text-xl font-black text-white">Cyberpunk 2077</h3>
                  <p className="text-xs text-zinc-400">Action RPG • Open World • Sci-Fi</p>
                </div>
                <ScoreBadge
                  score={previewScore}
                  confidence={0.88}
                  confidenceLabel="High"
                  size="md"
                />
              </div>

              {/* Live Narrative Preview */}
              <div className="w-full p-4 rounded-xl bg-card border border-border/80 flex flex-col gap-2.5 text-xs">
                <div className="flex items-center gap-1.5 text-indigo-400 font-bold text-[11px] uppercase tracking-wider">
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>AI Explanation Preview</span>
                </div>
                <p className="text-zinc-300 leading-relaxed italic">
                  "At <span className="font-bold text-white">{previewScore}% match</span>, Cyberpunk 2077 strongly resonates with your {Math.round(sampleNarrative * 100)}% story priority and {Math.round(sampleCombat * 100)}% combat preference."
                </p>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                    + Story Depth (91%)
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                    + Exploration Freedom (88%)
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 11 Dimensions Showcase */}
      <section className="w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="text-center mb-12">
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-400">
            Vector Architecture
          </span>
          <h2 className="text-3xl sm:text-4xl font-black text-white tracking-tight mt-1">
            Built across 11 core gameplay dimensions
          </h2>
          <p className="text-sm text-zinc-400 mt-2 max-w-xl mx-auto">
            We don't just rely on vague genre tags. We analyze games across 11 foundational mechanics.
          </p>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
          {[
            { title: 'Combat Depth', desc: 'Tactical execution & mastery ceilings' },
            { title: 'Narrative & Story', desc: 'Worldbuilding, lore & choices' },
            { title: 'Exploration Freedom', desc: 'Open world & emergent discovery' },
            { title: 'Challenge & Difficulty', desc: 'Punishment & mechanical skill' },
            { title: 'Progression & Crafting', desc: 'Skill trees, loot & systems' },
            { title: 'Multiplayer & Social', desc: 'Cooperative raids & competitive play' },
            { title: 'Horror & Tension', desc: 'Atmosphere, dread & survival' },
            { title: 'Pacing & Flow', desc: 'Deliberate tactical vs high kinetic' },
            { title: 'Session Length', desc: 'Quick bite-sized vs 100h campaigns' },
            { title: 'Replayability', desc: 'Roguelike loops & procedural depth' },
            { title: 'Art Style Affinity', desc: 'Stylized pixel to cinematic realism' },
          ].map((item, idx) => (
            <div key={idx} className="p-4 rounded-2xl bg-card border border-border/80 flex flex-col gap-1.5 glass-panel-hover">
              <span className="text-xs font-bold text-white">{item.title}</span>
              <span className="text-[11px] text-zinc-400">{item.desc}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
