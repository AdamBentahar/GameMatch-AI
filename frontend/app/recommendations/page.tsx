'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Sparkles,
  RefreshCw,
  SlidersHorizontal,
  Compass,
  Gem,
  BookOpen,
  Clock,
  Flame,
  Shuffle,
  LogIn,
  Gamepad2,
} from 'lucide-react';
import { Game, RecommendationItem } from '@/lib/types';
import { GameCard } from '@/components/ui/GameCard';
import { ExplainModal } from '@/components/ui/ExplainModal';
import { api } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface StrategyOption {
  id: string;
  label: string;
  icon: React.ReactNode;
  description: string;
}

const STRATEGIES: StrategyOption[] = [
  {
    id: 'for_you',
    label: 'For You',
    icon: <Sparkles className="w-3.5 h-3.5" />,
    description: 'Your continuous personalized feed blending 75% taste profile alignment, 15% nearby exploration, and 10% serendipity.',
  },
  {
    id: 'hidden_gems',
    label: 'Hidden Gems',
    icon: <Gem className="w-3.5 h-3.5" />,
    description: 'Critically acclaimed and under-the-radar titles matching your gaming taste without mainstream saturation.',
  },
  {
    id: 'deep_stories',
    label: 'Deep Stories',
    icon: <BookOpen className="w-3.5 h-3.5" />,
    description: 'Games prioritized for complex narrative depth, dialogue choices, and immersive emotional lore.',
  },
  {
    id: 'short_games',
    label: 'Short Games',
    icon: <Clock className="w-3.5 h-3.5" />,
    description: 'Bite-sized, focused campaigns you can comfortably complete in under 15 hours.',
  },
  {
    id: 'challenge',
    label: 'Challenge Yourself',
    icon: <Flame className="w-3.5 h-3.5" />,
    description: 'High mechanical demand, tactical combat depth, and unforgiving challenge calibrated to your skill.',
  },
  {
    id: 'discover_different',
    label: 'Discover Different',
    icon: <Shuffle className="w-3.5 h-3.5" />,
    description: 'Controlled departures introducing novel mechanics and fresh genres beyond your comfort zone.',
  },
];

export default function RecommendationsPage() {
  const { user } = useAuth();
  const [strategy, setStrategy] = useState<string>('for_you');
  const [recommendations, setRecommendations] = useState<RecommendationItem[]>([]);
  const [guestGames, setGuestGames] = useState<Game[]>([]);
  const [selectedPlatform, setSelectedPlatform] = useState<string>('all');
  const [selectedGenre, setSelectedGenre] = useState<string>('all');
  const [minMatch, setMinMatch] = useState<number>(0);
  const [isLoading, setIsLoading] = useState(true);
  const [activeExplain, setActiveExplain] = useState<{ game: Game; rec?: RecommendationItem } | null>(null);

  const fetchRecommendations = async () => {
    setIsLoading(true);
    try {
      if (user) {
        const res = await api.getRecommendations({
          strategy: strategy,
          platforms: selectedPlatform !== 'all' ? [selectedPlatform] : undefined,
          genres: selectedGenre !== 'all' ? [selectedGenre] : undefined,
          exclude_seen: true,
          limit: 30,
        });

        let filtered = res.items || [];
        if (minMatch > 0) {
          filtered = filtered.filter((item) => item.score >= minMatch);
        }

        setRecommendations(filtered);
      } else {
        // Guest mode: fetch trending games
        const gamesRes = await api.getTrendingGames(24);
        let filtered = gamesRes;
        if (selectedGenre !== 'all') {
          filtered = filtered.filter((g) => (g.genres || []).some((gen) => gen.toLowerCase() === selectedGenre.toLowerCase()));
        }
        if (selectedPlatform !== 'all') {
          filtered = filtered.filter((g) => (g.platforms || []).some((plat) => plat.toLowerCase().includes(selectedPlatform.toLowerCase())));
        }
        setGuestGames(filtered);
      }
    } catch (err) {
      console.error('Failed to fetch recommendations', err);
      // Fallback to trending
      try {
        const fallbackRes = await api.getTrendingGames(20);
        setGuestGames(fallbackRes);
      } catch {}
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchRecommendations();
  }, [user, strategy, selectedPlatform, selectedGenre, minMatch]);

  const handleDismissGame = async (gameId: string) => {
    setRecommendations((prev) => prev.filter((r) => r.game_id !== gameId));
    await api.logInteraction(gameId, 'rec_dismiss', { strategy });
  };

  const handleNotInterested = async (gameId: string) => {
    setRecommendations((prev) => prev.filter((r) => r.game_id !== gameId));
    await api.logInteraction(gameId, 'not_interested', { strategy });
  };

  const currentStrategy = STRATEGIES.find((s) => s.id === strategy) || STRATEGIES[0];
  const platforms = ['all', 'PC', 'PS5', 'PS4', 'Xbox Series X|S', 'Nintendo Switch'];
  const genres = ['all', 'RPG', 'Action RPG', 'Roguelike', 'Strategy', 'Survival Horror', 'Adventure', 'Indie'];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-400 mb-1">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Deterministic Discovery Feed</span>
          </div>
          <h1 className="text-3xl font-black text-white tracking-tight">
            Personalized Recommendations
          </h1>
          <p className="text-xs sm:text-sm text-zinc-400 mt-1 max-w-2xl">
            {currentStrategy.description}
          </p>
        </div>

        <button
          type="button"
          onClick={fetchRecommendations}
          disabled={isLoading}
          className="self-start md:self-auto px-4 py-2 rounded-xl bg-card border border-border/80 hover:border-indigo-500/40 text-xs font-semibold text-zinc-300 hover:text-white flex items-center gap-2 transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-indigo-400 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Matches</span>
        </button>
      </div>

      {/* Guest Mode Callout Banner */}
      {!user && (
        <div className="p-6 rounded-2xl bg-gradient-to-r from-indigo-950/60 via-card to-card border border-indigo-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <Gamepad2 className="w-6 h-6 text-indigo-400 shrink-0 mt-1" />
            <div>
              <h2 className="text-sm font-bold text-white">Unlock 100% Personalized Recommendations</h2>
              <p className="text-xs text-zinc-300 mt-1">
                You are currently viewing popular games in Guest Mode. Take our 2-minute Taste Quiz or sign in to calibrate your 11-dimensional gaming profile.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <Link
              href="/onboarding"
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold transition-colors"
            >
              Take Taste Quiz
            </Link>
            <Link
              href="/auth/login"
              className="px-4 py-2 rounded-xl bg-zinc-900 border border-zinc-700 hover:border-zinc-500 text-zinc-200 text-xs font-semibold flex items-center gap-1.5 transition-colors"
            >
              <LogIn className="w-3.5 h-3.5" />
              <span>Sign In</span>
            </Link>
          </div>
        </div>
      )}

      {/* Recommendation Strategy Tabs (Available when logged in) */}
      {user && (
        <div className="flex items-center gap-2 overflow-x-auto pb-2 border-b border-border/60 scrollbar-none">
          {STRATEGIES.map((strat) => {
            const isActive = strategy === strat.id;
            return (
              <button
                key={strat.id}
                type="button"
                onClick={() => setStrategy(strat.id)}
                className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold shrink-0 transition-all ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/25'
                    : 'bg-card/70 border border-border/80 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/60'
                }`}
              >
                {strat.icon}
                <span>{strat.label}</span>
              </button>
            );
          })}
        </div>
      )}

      {/* Filter Bar */}
      <div className="p-5 rounded-2xl bg-card border border-border/80 flex flex-wrap items-center justify-between gap-4">
        {/* Platform Selector */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold text-zinc-400 mr-1">Platform:</span>
          {platforms.map((plat) => (
            <button
              key={plat}
              type="button"
              onClick={() => setSelectedPlatform(plat)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                selectedPlatform === plat
                  ? 'bg-indigo-600 text-white shadow-glow'
                  : 'bg-zinc-900 text-zinc-400 hover:text-white hover:bg-zinc-800'
              }`}
            >
              {plat === 'all' ? 'All Platforms' : plat}
            </button>
          ))}
        </div>

        {/* Genre Selector */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold text-zinc-400 mr-1">Genre:</span>
          {genres.map((gen) => (
            <button
              key={gen}
              type="button"
              onClick={() => setSelectedGenre(gen)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                selectedGenre === gen
                  ? 'bg-indigo-600 text-white shadow-glow'
                  : 'bg-zinc-900 text-zinc-400 hover:text-white hover:bg-zinc-800'
              }`}
            >
              {gen === 'all' ? 'All Genres' : gen}
            </button>
          ))}
        </div>

        {/* Min Match Filter (When logged in) */}
        {user && (
          <div className="flex items-center gap-3">
            <span className="text-xs font-bold text-zinc-400">Min Match:</span>
            <div className="flex items-center gap-1.5">
              {[0, 75, 85, 90].map((score) => (
                <button
                  key={score}
                  type="button"
                  onClick={() => setMinMatch(score)}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-all ${
                    minMatch === score
                      ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                      : 'bg-zinc-900 text-zinc-500 hover:text-zinc-300'
                  }`}
                >
                  {score === 0 ? 'Any' : `${score}%+`}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Recommendations / Guest Feed Grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {[...Array(8)].map((_, i) => (
            <div
              key={i}
              className="aspect-[16/22] rounded-2xl bg-card/40 border border-border/40 animate-pulse"
            />
          ))}
        </div>
      ) : user ? (
        recommendations.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {recommendations.map((item) => (
              <GameCard
                key={item.game_id}
                game={item.game}
                recommendation={item}
                onOpenExplain={(g, r) => setActiveExplain({ game: g, rec: r })}
                onDismiss={handleDismissGame}
                onNotInterested={handleNotInterested}
              />
            ))}
          </div>
        ) : (
          <div className="p-12 rounded-2xl bg-card border border-border/80 text-center flex flex-col items-center justify-center gap-3">
            <div className="w-12 h-12 rounded-full bg-zinc-900 flex items-center justify-center text-zinc-500">
              <SlidersHorizontal className="w-5 h-5" />
            </div>
            <h3 className="text-base font-bold text-white">No games matched this strategy filter</h3>
            <p className="text-xs text-zinc-400 max-w-sm">
              Try switching to &apos;All Platforms&apos; or &apos;All Genres&apos; to explore more games in this category.
            </p>
            <button
              type="button"
              onClick={() => {
                setSelectedPlatform('all');
                setSelectedGenre('all');
                setMinMatch(0);
              }}
              className="mt-2 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-500 transition-colors"
            >
              Reset Filters
            </button>
          </div>
        )
      ) : guestGames.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {guestGames.map((game) => (
            <GameCard key={game.id} game={game} />
          ))}
        </div>
      ) : (
        <div className="p-12 rounded-2xl bg-card border border-border/80 text-center flex flex-col items-center justify-center gap-3">
          <h3 className="text-base font-bold text-white">No games found</h3>
          <p className="text-xs text-zinc-400 max-w-sm">
            Try resetting your platform or genre filters.
          </p>
        </div>
      )}

      {/* Explain Modal */}
      {activeExplain && (
        <ExplainModal
          game={activeExplain.game}
          recommendation={activeExplain.rec}
          isOpen={true}
          onClose={() => setActiveExplain(null)}
        />
      )}
    </div>
  );
}
