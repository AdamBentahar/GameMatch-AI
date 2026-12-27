'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Sparkles, Compass, User as UserIcon, RefreshCw, Flame, ArrowRight, ShieldCheck } from 'lucide-react';
import { Game, RecommendationItem, TasteProfile } from '@/lib/types';
import { GameCard } from '@/components/ui/GameCard';
import { DimensionRadar } from '@/components/ui/DimensionRadar';
import { ExplainModal } from '@/components/ui/ExplainModal';
import { api } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

export default function DashboardPage() {
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const [recommendations, setRecommendations] = useState<RecommendationItem[]>([]);
  const [tasteProfile, setTasteProfile] = useState<TasteProfile | null>(null);
  const [trendingGames, setTrendingGames] = useState<Game[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeExplainGame, setActiveExplainGame] = useState<{ game: Game; rec?: RecommendationItem } | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push('/auth/login');
      return;
    }

    async function loadDashboardData() {
      try {
        const [recsRes, profileRes, trendingRes] = await Promise.all([
          api.getRecommendations({ limit: 8 }),
          api.getTasteProfile(),
          api.getTrendingGames(4),
        ]);

        setRecommendations(recsRes.items);
        setTasteProfile(profileRes);
        setTrendingGames(trendingRes);
      } catch (err) {
        console.error('Failed to load dashboard data', err);
      } finally {
        setIsLoading(false);
      }
    }

    if (user) {
      loadDashboardData();
    }
  }, [user, authLoading, router]);

  const handleRateUpdate = async () => {
    // Refresh recommendations & profile after user rates a game
    try {
      const [recsRes, profileRes] = await Promise.all([
        api.getRecommendations({ limit: 8 }),
        api.getTasteProfile(),
      ]);
      setRecommendations(recsRes.items);
      setTasteProfile(profileRes);
    } catch (err) {
      console.error('Failed to refresh data after rating', err);
    }
  };

  if (authLoading || isLoading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-3">
        <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
        <p className="text-xs text-zinc-400">Loading your personalized gaming hub...</p>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-10">
      {/* Top Welcome Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 md:p-8 rounded-3xl bg-card border border-border/80 shadow-2xl relative overflow-hidden">
        <div className="flex flex-col gap-1.5 z-10">
          <div className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-400">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Welcome, {user?.display_name || 'Gamer'}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-black text-white tracking-tight">
            Your Discovery Feed
          </h1>
          {tasteProfile && (
            <div className="flex flex-wrap items-center gap-2 mt-1">
              <span className="px-3 py-1 rounded-lg bg-indigo-500/20 border border-indigo-500/30 text-indigo-300 text-xs font-bold">
                {tasteProfile.primary_archetype}
              </span>
              <span className="text-xs text-zinc-400">
                • {tasteProfile.total_ratings_count} games calibrated ({tasteProfile.confidence_level} Confidence)
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-3 z-10">
          <Link
            href="/recommendations"
            className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs shadow-glow transition-all hover:scale-105 flex items-center gap-2"
          >
            <Compass className="w-4 h-4" />
            <span>Explore All Matches</span>
          </Link>
          <Link
            href="/profile"
            className="px-4 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white font-semibold text-xs transition-colors flex items-center gap-1.5"
          >
            <UserIcon className="w-4 h-4" />
            <span>View Radar Profile</span>
          </Link>
        </div>

        {/* Ambient Glow */}
        <div className="absolute right-0 top-0 w-80 h-80 bg-indigo-600/10 blur-[90px] rounded-full pointer-events-none" />
      </div>

      {/* Top Section Grid: Top Recommendations + Taste Profile Radar */}
      <div className="grid lg:grid-cols-3 gap-8 items-start">
        {/* Main Recommendation Feed (2 Cols) */}
        <div className="lg:col-span-2 flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-indigo-400" />
              <h2 className="text-xl font-bold text-white tracking-tight">
                Top Matches for You
              </h2>
            </div>
            <span className="text-xs text-zinc-400">
              Ranked by deterministic cosine similarity
            </span>
          </div>

          {recommendations.length === 0 ? (
            <div className="p-8 rounded-2xl bg-card border border-border/80 text-center flex flex-col items-center gap-3">
              <Compass className="w-8 h-8 text-zinc-600" />
              <h3 className="text-sm font-bold text-white">No recommendations yet</h3>
              <p className="text-xs text-zinc-400 max-w-sm">
                Rate at least 3 games to generate your personalized discovery list.
              </p>
              <Link
                href="/onboarding"
                className="mt-2 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold shadow-glow"
              >
                Rate Games Now
              </Link>
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 gap-6">
              {recommendations.map((rec) => (
                <GameCard
                  key={rec.game_id}
                  game={rec.game}
                  recommendation={rec}
                  onRate={handleRateUpdate}
                  onOpenExplain={(g, r) => setActiveExplainGame({ game: g, rec: r })}
                />
              ))}
            </div>
          )}
        </div>

        {/* Right Sidebar: Taste Profile Summary Radar */}
        <div className="flex flex-col gap-6">
          <div className="p-6 rounded-3xl bg-card border border-border/80 shadow-xl flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white tracking-tight">
                Your Taste Profile
              </h3>
              <Link href="/profile" className="text-xs text-indigo-400 hover:text-indigo-300 font-semibold">
                Adjust Weights →
              </Link>
            </div>

            {tasteProfile && (
              <>
                <DimensionRadar
                  dimensions={tasteProfile.dimensions}
                  size={280}
                />

                <div className="flex flex-col gap-2 pt-2 border-t border-border/60">
                  <span className="text-xs font-bold text-zinc-300">Strongest Alignments:</span>
                  <div className="flex flex-wrap gap-1.5">
                    {tasteProfile.strongest_affinities.map((item, idx) => (
                      <span
                        key={idx}
                        className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-500/15 border border-indigo-500/30 text-indigo-300"
                      >
                        {item}
                      </span>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Quick Trending games shelf */}
          <div className="p-6 rounded-3xl bg-card border border-border/80 flex flex-col gap-4">
            <div className="flex items-center gap-2">
              <Flame className="w-4 h-4 text-amber-400" />
              <h3 className="text-sm font-bold text-white">Trending in Catalog</h3>
            </div>

            <div className="flex flex-col gap-3">
              {trendingGames.map((game) => (
                <Link
                  key={game.id}
                  href={`/games/${game.slug || game.id}`}
                  className="flex items-center justify-between p-2 rounded-xl hover:bg-zinc-800/60 transition-colors"
                >
                  <div className="flex flex-col">
                    <span className="text-xs font-bold text-white line-clamp-1">{game.title}</span>
                    <span className="text-[10px] text-zinc-400">{game.genres[0]}</span>
                  </div>
                  <span className="text-xs font-bold text-indigo-400">★ {game.critic_score || 90}</span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* AI Explanation Modal */}
      {activeExplainGame && (
        <ExplainModal
          game={activeExplainGame.game}
          recommendation={activeExplainGame.rec}
          isOpen={true}
          onClose={() => setActiveExplainGame(null)}
        />
      )}
    </div>
  );
}
