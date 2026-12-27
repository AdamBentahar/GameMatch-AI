'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import {
  User as UserIcon,
  Sparkles,
  Sliders,
  RefreshCw,
  Trash2,
  CheckCircle2,
  Star,
  ThumbsUp,
  ThumbsDown,
  ShieldAlert,
  Zap,
  Compass,
  Info,
  Layers,
} from 'lucide-react';
import { TasteProfile, RatingWithGame } from '@/lib/types';
import { DimensionRadar } from '@/components/ui/DimensionRadar';
import { api } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

export default function ProfilePage() {
  const { user } = useAuth();
  const [profile, setProfile] = useState<TasteProfile | null>(null);
  const [ratings, setRatings] = useState<RatingWithGame[]>([]);
  const [customWeights, setCustomWeights] = useState<Record<string, number>>({});
  const [isSavingWeights, setIsSavingWeights] = useState(false);
  const [savedNotification, setSavedNotification] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  const loadData = async () => {
    try {
      const [profileRes, ratingsRes] = await Promise.all([
        api.getTasteProfile(),
        api.getUserRatings(),
      ]);
      setProfile(profileRes);
      setRatings(ratingsRes);

      const weightsMap: Record<string, number> = {};
      profileRes.dimensions.forEach((d) => {
        weightsMap[d.dimension_key] = d.weight;
      });
      setCustomWeights(weightsMap);
    } catch (err) {
      console.error('Failed to load profile', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (user) {
      loadData();
    }
  }, [user]);

  const handleSaveWeights = async () => {
    setIsSavingWeights(true);
    try {
      await api.updatePreferences({ custom_dimension_weights: customWeights });
      setSavedNotification(true);
      setTimeout(() => setSavedNotification(false), 3000);
      await loadData();
    } catch (err) {
      console.error('Failed to save weights', err);
    } finally {
      setIsSavingWeights(false);
    }
  };

  const handleDeleteRating = async (gameId: string) => {
    try {
      await api.deleteRating(gameId);
      await loadData();
    } catch (err) {
      console.error('Failed to delete rating', err);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-3">
        <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
        <p className="text-xs text-zinc-400">Loading your taste profile...</p>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-8">
      {/* Profile Header */}
      <div className="p-8 rounded-3xl bg-card border border-border/80 shadow-card flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl bg-indigo-600 flex items-center justify-center text-2xl font-black text-white shadow-sm">
            {user?.display_name.charAt(0)}
          </div>
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400 mb-0.5">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Gamer Identity</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-black text-white tracking-tight">
              {user?.display_name}
            </h1>
            <p className="text-xs text-zinc-400">
              {user?.email} • {profile?.confidence_level} Confidence ({profile?.total_ratings_count ?? 0} games rated)
            </p>
          </div>
        </div>

        {profile && (
          <div className="flex flex-col items-start md:items-end gap-1">
            <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-500">
              Your Gaming Archetype
            </span>
            <span className="px-3.5 py-1.5 rounded-xl bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 font-bold text-sm">
              {profile.primary_archetype}
            </span>
          </div>
        )}
      </div>

      {/* Data-Driven Confidence Level Callout (Section 8) */}
      {profile && (
        profile.total_ratings_count === 0 ? (
          <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-amber-500/20 text-amber-400 flex items-center justify-center shrink-0">
                <ShieldAlert className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-xs sm:text-sm font-bold text-white">Low Confidence (0 Games Rated)</h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  Your taste vector is currently estimated only from the cold-start onboarding quiz. Rate games in your library to reach High Confidence.
                </p>
              </div>
            </div>
            <Link
              href="/onboarding"
              className="px-3.5 py-1.5 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-300 text-xs font-bold transition-colors shrink-0 text-center"
            >
              Calibrate Profile →
            </Link>
          </div>
        ) : (
          <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-xs sm:text-sm font-bold text-white">{profile.confidence_level} Confidence Profile</h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  Calibrated across {profile.total_ratings_count} verified game rating{profile.total_ratings_count > 1 ? 's' : ''} and behavioral signals.
                </p>
              </div>
            </div>
            <span className="text-xs font-mono font-bold text-emerald-400 px-3 py-1 rounded-xl bg-emerald-500/20 border border-emerald-500/30">
              {profile.confidence_level}
            </span>
          </div>
        )
      )}

      {/* 2-Column Grid: Radar Visualization + Dimension Weight Customizer */}
      <div className="grid lg:grid-cols-2 gap-8 items-start">
        {/* Left: 11-D Radar Chart & Interpretation */}
        <div className="p-6 sm:p-8 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-6">
          <div>
            <h2 className="text-lg font-bold text-white tracking-tight">
              11-Dimension Radar Spectrum
            </h2>
            <p className="text-xs text-zinc-400 mt-1">
              Your normalized preference values across mechanics, storytelling, and systems.
            </p>
          </div>

          {profile && (
            <>
              <div className="flex justify-center py-2">
                <DimensionRadar dimensions={profile.dimensions} size={320} />
              </div>

              <div className="p-4 rounded-2xl bg-zinc-900/60 border border-border/60 flex flex-col gap-2 text-xs">
                <span className="font-bold text-zinc-300">Archetype Summary:</span>
                <p className="text-zinc-400 leading-relaxed">
                  {profile.archetype_description}
                </p>
              </div>
            </>
          )}
        </div>

        {/* Right: Dimension Weights Tuner */}
        <div className="p-6 sm:p-8 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
                <Sliders className="w-4 h-4 text-indigo-400" />
                <span>Fine-Tune Dimension Weights</span>
              </h2>
              <p className="text-xs text-zinc-400 mt-1">
                Customize how heavily each dimension impacts your recommendations (1.0 = normal, 2.0+ = high priority).
              </p>
            </div>

            <button
              type="button"
              disabled={isSavingWeights}
              onClick={handleSaveWeights}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs shadow-glow transition-all disabled:opacity-50"
            >
              {isSavingWeights ? 'Saving...' : 'Save Weights'}
            </button>
          </div>

          {savedNotification && (
            <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-semibold flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              <span>Dimension weights saved! Recommendations updated.</span>
            </div>
          )}

          <div className="flex flex-col gap-4 max-h-[420px] overflow-y-auto pr-2">
            {profile?.dimensions.map((dim) => {
              const currentWeight = customWeights[dim.dimension_key] ?? dim.weight;
              return (
                <div key={dim.dimension_key} className="p-3 rounded-xl bg-zinc-900/60 border border-border/60 flex flex-col gap-2">
                  <div className="flex justify-between items-center text-xs font-semibold">
                    <span className="text-zinc-200">{dim.display_name}</span>
                    <span className="text-indigo-400 font-bold font-mono">{currentWeight.toFixed(1)}x</span>
                  </div>
                  <input
                    type="range"
                    min="0.2"
                    max="2.5"
                    step="0.1"
                    value={currentWeight}
                    onChange={(e) =>
                      setCustomWeights((prev) => ({
                        ...prev,
                        [dim.dimension_key]: parseFloat(e.target.value),
                      }))
                    }
                    className="w-full accent-indigo-500 cursor-pointer"
                  />
                  <div className="flex justify-between text-[10px] text-zinc-500">
                    <span>{dim.low_label}</span>
                    <span>{dim.high_label}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Taste Profile Intelligence & Explainability Section (Phase 4) */}
      <div className="p-6 sm:p-8 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-white tracking-tight flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-400" />
              <span>Taste Profile Intelligence</span>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                Multi-Layer Model
              </span>
            </h2>
            <p className="text-xs text-zinc-400 mt-1">
              Transparent breakdown of your positive affinities, avoidances, and evidence citations.
            </p>
          </div>

          {profile?.explanation?.evidence_count !== undefined && (
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-zinc-900/80 border border-border/80 text-xs text-zinc-300 w-fit">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span>Based on <strong>{profile.explanation.evidence_count}</strong> taste signals</span>
            </div>
          )}
        </div>

        {/* Live Session Intent Indicator */}
        {profile?.session_preferences && Object.keys(profile.session_preferences).length > 0 && (
          <div className="p-4 rounded-2xl bg-indigo-950/30 border border-indigo-500/30 flex items-center justify-between gap-4 text-xs">
            <div className="flex items-center gap-2 text-indigo-300 font-semibold">
              <Compass className="w-4 h-4 text-cyan-400 shrink-0" />
              <span>Active Chat Session Filter:</span>
              <div className="flex items-center gap-1.5 flex-wrap">
                {profile.session_preferences.max_length_hours && (
                  <span className="px-2 py-0.5 rounded-lg bg-indigo-500/20 text-indigo-200 border border-indigo-500/30">
                    ≤ {profile.session_preferences.max_length_hours} hrs
                  </span>
                )}
                {profile.session_preferences.single_player_only && (
                  <span className="px-2 py-0.5 rounded-lg bg-indigo-500/20 text-indigo-200 border border-indigo-500/30">
                    Single-Player Only
                  </span>
                )}
                {profile.session_preferences.current_mood && (
                  <span className="px-2 py-0.5 rounded-lg bg-indigo-500/20 text-indigo-200 border border-indigo-500/30">
                    Mood: {profile.session_preferences.current_mood}
                  </span>
                )}
              </div>
            </div>
            <span className="text-[11px] text-zinc-400">Temporary session overlay</span>
          </div>
        )}

        {/* 3-Column Preference & Evidence Grid */}
        <div className="grid md:grid-cols-3 gap-6 items-start">
          {/* Column 1: You Seem to Enjoy */}
          <div className="p-5 rounded-2xl bg-zinc-900/60 border border-border/60 flex flex-col gap-4">
            <div className="flex items-center gap-2 text-xs font-bold text-emerald-400">
              <ThumbsUp className="w-4 h-4" />
              <span>You Seem to Enjoy</span>
            </div>

            {profile?.explanation?.highlights && profile.explanation.highlights.length > 0 ? (
              <div className="flex flex-col gap-2">
                {profile.explanation.highlights.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-xl bg-emerald-950/20 border border-emerald-500/20 flex items-center justify-between text-xs"
                  >
                    <span className="text-zinc-200 capitalize font-medium">{item}</span>
                    <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300">
                      HIGH FIT
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-zinc-500 italic">
                Rate games with rich narrative or combat to establish strong positive affinities.
              </p>
            )}
          </div>

          {/* Column 2: You Tend to Avoid */}
          <div className="p-5 rounded-2xl bg-zinc-900/60 border border-border/60 flex flex-col gap-4">
            <div className="flex items-center gap-2 text-xs font-bold text-rose-400">
              <ThumbsDown className="w-4 h-4" />
              <span>You Tend to Avoid</span>
            </div>

            {profile?.explanation?.avoidances && profile.explanation.avoidances.length > 0 ? (
              <div className="flex flex-col gap-2">
                {profile.explanation.avoidances.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-xl bg-rose-950/20 border border-rose-500/20 flex items-center justify-between text-xs"
                  >
                    <span className="text-zinc-200 capitalize font-medium">{item}</span>
                    <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300">
                      PENALIZED
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-zinc-500 italic">
                No strong negative avoidances detected yet. Low ratings or explicit chat feedback will appear here.
              </p>
            )}
          </div>

          {/* Column 3: Why GameMatch Knows This (Evidence & Citations) */}
          <div className="p-5 rounded-2xl bg-zinc-900/60 border border-border/60 flex flex-col gap-4">
            <div className="flex items-center gap-2 text-xs font-bold text-indigo-400">
              <Info className="w-4 h-4" />
              <span>Why GameMatch Knows This</span>
            </div>

            {profile?.explanation?.sample_reasons && profile.explanation.sample_reasons.length > 0 ? (
              <div className="flex flex-col gap-2">
                {profile.explanation.sample_reasons.map((reason, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-xl bg-zinc-950/60 border border-border/60 text-xs text-zinc-300 leading-relaxed flex items-start gap-2"
                  >
                    <span className="text-indigo-400 mt-0.5 shrink-0">•</span>
                    <span>{reason}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-zinc-500 italic">
                Rated games and conversational signals provide transparent citations here.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Bottom Section: Rated Games History */}
      <div className="p-6 sm:p-8 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-white tracking-tight">
              Your Rating History ({ratings.length})
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              These games are currently training your deterministic recommendation vector.
            </p>
          </div>

          <Link
            href="/onboarding"
            className="px-3.5 py-1.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-xs font-semibold text-zinc-300 hover:text-white transition-colors"
          >
            Rate More Games
          </Link>
        </div>

        {ratings.length === 0 ? (
          <div className="p-8 text-center text-xs text-zinc-500">
            You haven't rated any games yet.
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {ratings.map((r) => (
              <div
                key={r.id}
                className="flex items-center justify-between p-3.5 rounded-2xl bg-zinc-900/80 border border-border/60 gap-3 group"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="relative w-12 h-12 rounded-xl overflow-hidden bg-zinc-950 shrink-0 border border-white/5">
                    <Image
                      src={r.game_cover_image}
                      alt={r.game_title}
                      fill
                      className="object-cover"
                    />
                  </div>
                  <div className="flex flex-col min-w-0">
                    <span className="text-xs font-bold text-white truncate">{r.game_title}</span>
                    <div className="flex items-center gap-1 text-[11px] text-amber-400 font-bold">
                      <Star className="w-3 h-3 fill-amber-400" />
                      <span>{r.overall_rating.toFixed(1)}</span>
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => handleDeleteRating(r.game_id)}
                  className="p-2 rounded-lg text-zinc-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors shrink-0"
                  title="Delete Rating"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
