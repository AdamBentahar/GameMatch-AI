'use client';

import React, { useState, useEffect, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { Scale, Plus, X, Sparkles, RefreshCw } from 'lucide-react';
import { Game, CompareResponse } from '@/lib/types';
import { ScoreBadge } from '@/components/ui/ScoreBadge';
import { getGameImageUrl } from '@/lib/media';
import { api } from '@/lib/api-client';

function CompareContent() {
  const searchParams = useSearchParams();
  const initialIds = (searchParams.get('ids')?.split(',') || []).map((s) => s.trim()).filter(Boolean);

  const getInitialSelection = () => {
    if (initialIds.length >= 2) return initialIds;
    if (initialIds.length === 1) {
      const partner = initialIds[0] === 'game-bg3-0001' ? 'game-eldenring-0005' : 'game-bg3-0001';
      return [initialIds[0], partner];
    }
    return ['game-bg3-0001', 'game-eldenring-0005'];
  };

  const [selectedGameIds, setSelectedGameIds] = useState<string[]>(getInitialSelection);
  const [allGames, setAllGames] = useState<Game[]>([]);
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function loadCatalog() {
      try {
        const gamesRes = await api.getTrendingGames(30);
        setAllGames(gamesRes);
      } catch (err) {
        console.error('Failed to load games', err);
      }
    }
    loadCatalog();
  }, []);

  const fetchComparison = async () => {
    if (selectedGameIds.length < 2) return;
    setIsLoading(true);
    try {
      const res = await api.compareGames(selectedGameIds);
      setCompareData(res);
    } catch (err) {
      console.error('Failed to compare games', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchComparison();
  }, [selectedGameIds]);

  const handleAddGame = (gameId: string) => {
    if (selectedGameIds.includes(gameId) || selectedGameIds.length >= 4) return;
    setSelectedGameIds([...selectedGameIds, gameId]);
  };

  const handleRemoveGame = (gameId: string) => {
    if (selectedGameIds.length <= 2) return;
    setSelectedGameIds(selectedGameIds.filter((id) => id !== gameId));
  };

  const dimensionsList = [
    { key: 'narrative_depth', label: 'Story & Lore' },
    { key: 'combat_depth', label: 'Combat Depth' },
    { key: 'exploration_freedom', label: 'Exploration' },
    { key: 'challenge_difficulty', label: 'Difficulty' },
    { key: 'progression_crafting', label: 'Progression' },
    { key: 'multiplayer_social', label: 'Multiplayer' },
    { key: 'horror_tolerance', label: 'Horror & Tension' },
    { key: 'pacing', label: 'Pacing & Speed' },
    { key: 'replayability', label: 'Replayability' },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-8">
      <div>
        <div className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-400 mb-1">
          <Scale className="w-3.5 h-3.5" />
          <span>Side-by-Side Analysis</span>
        </div>
        <h1 className="text-3xl font-black text-white tracking-tight">
          Game Comparison Matrix
        </h1>
        <p className="text-xs sm:text-sm text-zinc-400 mt-1">
          Compare 2 to 4 titles across 11 gameplay dimensions and personalized match scores.
        </p>
      </div>

      {/* Select Games Strip */}
      <div className="p-4 rounded-2xl bg-card border border-border/80 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2 text-xs text-zinc-400">
          <span>Currently Comparing ({selectedGameIds.length}/4 games):</span>
        </div>

        {selectedGameIds.length < 4 && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-zinc-400">Add to compare:</span>
            <select
              onChange={(e) => {
                if (e.target.value) handleAddGame(e.target.value);
                e.target.value = '';
              }}
              className="px-3 py-1.5 rounded-xl bg-zinc-900 border border-border text-xs text-zinc-200 focus:outline-none focus:border-indigo-500"
            >
              <option value="">Select a game...</option>
              {allGames
                .filter((g) => !selectedGameIds.includes(g.id))
                .map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.title}
                  </option>
                ))}
            </select>
          </div>
        )}
      </div>

      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 gap-3">
          <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
          <p className="text-xs text-zinc-400">Calculating dimension contrast matrix...</p>
        </div>
      ) : compareData ? (
        <div className="flex flex-col gap-8">
          {/* Summary Narrative Banner */}
          <div className="p-5 rounded-2xl bg-gradient-to-r from-indigo-950/40 via-card to-card border border-indigo-500/30 flex items-center gap-3">
            <Sparkles className="w-5 h-5 text-indigo-400 shrink-0" />
            <p className="text-xs sm:text-sm text-zinc-200 font-medium leading-relaxed">
              {compareData.summary}
            </p>
          </div>

          {/* Comparison Grid Table */}
          <div className="overflow-x-auto">
            <div className="min-w-[640px] grid gap-4" style={{ gridTemplateColumns: `180px repeat(${compareData.games.length}, 1fr)` }}>
              {/* Row 1: Game Headers */}
              <div className="font-bold text-xs uppercase tracking-wider text-zinc-500 self-end pb-3">
                Attributes
              </div>
              {compareData.games.map(({ game, match_score, confidence }) => (
                <div key={game.id} className="flex flex-col p-4 rounded-2xl bg-card border border-border/80 relative group">
                  {selectedGameIds.length > 2 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveGame(game.id)}
                      className="absolute top-2 right-2 p-1 rounded-full bg-zinc-800 hover:bg-rose-500/20 text-zinc-400 hover:text-rose-300 transition-colors"
                      title="Remove game"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  )}

                  <Link href={`/games/${game.slug || game.id}`} className="block">
                    <div className="relative aspect-[16/10] rounded-xl overflow-hidden mb-3 bg-zinc-900 border border-white/5 group-hover:border-indigo-500/50 transition-colors">
                      {getGameImageUrl(game.cover_image, 'medium') ? (
                        <Image
                          src={getGameImageUrl(game.cover_image, 'medium')!}
                          alt={game.title}
                          fill
                          className="object-cover group-hover:scale-105 transition-transform duration-300"
                        />
                      ) : (
                        <div className="w-full h-full flex items-center justify-center p-2 text-center text-[10px] text-zinc-500 font-semibold">
                          {game.title}
                        </div>
                      )}
                    </div>
                    <h3 className="text-sm font-bold text-white tracking-tight line-clamp-1 group-hover:text-indigo-400 transition-colors">
                      {game.title}
                    </h3>
                  </Link>
                  <span className="text-[11px] text-zinc-400 line-clamp-1">{game.genres?.[0] || 'Game'}</span>

                  {match_score !== undefined && (
                    <div className="mt-3">
                      <ScoreBadge score={match_score} confidence={confidence} size="sm" />
                    </div>
                  )}
                </div>
              ))}

              {/* Row 2: Price & Critic Score */}
              <div className="text-xs font-semibold text-zinc-400 self-center py-2 border-t border-border/60">
                Price & Critic Score
              </div>
              {compareData.games.map(({ game }) => (
                <div key={game.id} className="text-xs text-zinc-300 font-bold self-center py-2 border-t border-border/60">
                  {typeof game.base_price === 'number'
                    ? game.base_price === 0
                      ? 'Free'
                      : `$${game.base_price.toFixed(2)}`
                    : 'N/A'}{' '}
                  • ★ {game.critic_score || 'N/A'}
                </div>
              ))}

              {/* Row 3: Platforms */}
              <div className="text-xs font-semibold text-zinc-400 self-center py-2 border-t border-border/60">
                Platforms
              </div>
              {compareData.games.map(({ game }) => (
                <div key={game.id} className="flex flex-wrap gap-1 py-2 border-t border-border/60">
                  {(game.platforms || []).map((p) => (
                    <span key={p} className="px-1.5 py-0.5 rounded text-[10px] bg-zinc-900 text-zinc-400">
                      {p}
                    </span>
                  ))}
                </div>
              ))}

              {/* Dimension Rows */}
              {dimensionsList.map((dim) => (
                <React.Fragment key={dim.key}>
                  <div className="text-xs font-semibold text-zinc-400 self-center py-2.5 border-t border-border/60">
                    {dim.label}
                  </div>
                  {compareData.games.map(({ game, dimension_scores }) => {
                    const val = dimension_scores?.[dim.key] ?? 0.5;
                    const pct = Math.round(val * 100);
                    return (
                      <div key={game.id} className="flex flex-col gap-1 py-2.5 border-t border-border/60">
                        <div className="flex justify-between text-[11px] font-bold">
                          <span className="text-zinc-300">{pct}%</span>
                        </div>
                        <div className="w-full h-1.5 bg-zinc-800 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-indigo-500 to-cyan-400 rounded-full"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </React.Fragment>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<div className="p-10 text-center text-xs text-zinc-500">Loading comparison...</div>}>
      <CompareContent />
    </Suspense>
  );
}
