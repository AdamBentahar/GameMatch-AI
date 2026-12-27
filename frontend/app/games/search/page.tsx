'use client';

import React, { useState, useEffect, Suspense } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Search as SearchIcon, Filter, RefreshCw, ChevronLeft, ChevronRight, SlidersHorizontal, ArrowUpDown } from 'lucide-react';
import { Game } from '@/lib/types';
import { GameCard } from '@/components/ui/GameCard';
import { api } from '@/lib/api-client';

const GENRES = [
  'All',
  'Action',
  'Adventure',
  'RPG',
  'Strategy',
  'Shooter',
  'Indie',
  'Simulation',
  'Puzzle',
];

const PLATFORMS = [
  { id: 'all', label: 'All Platforms' },
  { id: 'PC', label: 'PC' },
  { id: 'PS5', label: 'PS5' },
  { id: 'PS4', label: 'PS4' },
  { id: 'Xbox Series X|S', label: 'Xbox Series X|S' },
  { id: 'Xbox One', label: 'Xbox One' },
  { id: 'Nintendo Switch', label: 'Nintendo Switch' },
  { id: 'Mac', label: 'Mac' },
  { id: 'Linux', label: 'Linux' },
];

const SORT_OPTIONS = [
  { id: '', label: 'Default' },
  { id: 'critic_score', label: 'Critic Score (High → Low)' },
  { id: 'title', label: 'Title (A → Z)' },
  { id: 'price_asc', label: 'Price (Low → High)' },
  { id: 'price_desc', label: 'Price (High → Low)' },
  { id: 'release_date', label: 'Release Date (Newest)' },
];

function SearchContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const initialQ = searchParams.get('q') || '';
  const initialGenre = searchParams.get('genre') || 'All';

  const [query, setQuery] = useState(initialQ);
  const [selectedGenre, setSelectedGenre] = useState(initialGenre);
  const [selectedPlatform, setSelectedPlatform] = useState('all');
  const [sortBy, setSortBy] = useState('');
  const [games, setGames] = useState<Game[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [isLoading, setIsLoading] = useState(true);

  const handleSearch = async (currentPage = 1) => {
    setIsLoading(true);
    try {
      const res = await api.searchGames({
        q: query.trim() || undefined,
        genres: selectedGenre !== 'All' ? [selectedGenre] : undefined,
        platforms: selectedPlatform !== 'all' ? [selectedPlatform] : undefined,
        sort_by: sortBy || undefined,
        page: currentPage,
        page_size: 24,
      });
      setGames(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(res.total_pages || Math.ceil((res.total || 0) / 24) || 1);
      setPage(currentPage);
    } catch (err) {
      console.error('Search failed', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      handleSearch(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [query, selectedGenre, selectedPlatform, sortBy]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-8">
      <div>
        <h1 className="text-3xl font-black text-white tracking-tight">
          Game Catalog & Search
        </h1>
        <p className="text-xs sm:text-sm text-zinc-400 mt-1">
          Explore tens of thousands of games with calibrated 11-dimensional feature vectors.
        </p>
      </div>

      {/* Search & Filter Controls */}
      <div className="flex flex-col gap-4">
        {/* Input Bar */}
        <div className="relative flex items-center">
          <SearchIcon className="absolute left-4 w-5 h-5 text-zinc-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search games by title, genre, developer (e.g. Cyberpunk, Portal, Terraria, RPG)..."
            className="w-full pl-12 pr-4 py-3.5 rounded-2xl bg-card border border-border/80 text-white placeholder:text-zinc-600 focus:outline-none focus:border-indigo-500 shadow-xl transition-colors text-sm"
          />
        </div>

        {/* Filters and Sorting Row */}
        <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl bg-card border border-border/80">
          {/* Genre Pills */}
          <div className="flex flex-wrap items-center gap-1.5 overflow-x-auto py-1">
            <span className="text-xs font-semibold text-zinc-500 mr-1 flex items-center gap-1">
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>Genre:</span>
            </span>
            {GENRES.map((genre) => (
              <button
                key={genre}
                type="button"
                onClick={() => setSelectedGenre(genre)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold transition-all ${
                  selectedGenre === genre
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'bg-zinc-900/80 text-zinc-400 hover:text-white hover:bg-zinc-800'
                }`}
              >
                {genre}
              </button>
            ))}
          </div>

          {/* Platform & Sort Selectors */}
          <div className="flex flex-wrap items-center gap-3 ml-auto">
            {/* Platform dropdown */}
            <select
              value={selectedPlatform}
              onChange={(e) => setSelectedPlatform(e.target.value)}
              className="px-3 py-1.5 rounded-xl bg-zinc-900 border border-border text-xs text-zinc-300 focus:outline-none focus:border-indigo-500"
            >
              {PLATFORMS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>

            {/* Sort dropdown */}
            <div className="flex items-center gap-1.5">
              <ArrowUpDown className="w-3.5 h-3.5 text-zinc-500" />
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="px-3 py-1.5 rounded-xl bg-zinc-900 border border-border text-xs text-zinc-300 focus:outline-none focus:border-indigo-500"
              >
                {SORT_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Search Results */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 gap-3">
          <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
          <p className="text-xs text-zinc-400">Searching catalog...</p>
        </div>
      ) : games.length === 0 ? (
        <div className="p-12 rounded-3xl bg-card border border-border/80 text-center flex flex-col items-center gap-3">
          <SearchIcon className="w-8 h-8 text-zinc-600" />
          <h3 className="text-sm font-bold text-white">No games found</h3>
          <p className="text-xs text-zinc-400">Try adjusting your search keyword, genre, or platform filter.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-400">
              Showing {games.length} of {total.toLocaleString()} games (Page {page} of {totalPages.toLocaleString()})
            </span>

            {/* Pagination buttons */}
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || isLoading}
                onClick={() => handleSearch(page - 1)}
                className="p-2 rounded-xl bg-card border border-border hover:bg-zinc-800 text-zinc-300 disabled:opacity-40 transition-colors"
                title="Previous Page"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span className="text-xs font-mono text-zinc-400 px-2">
                {page} / {totalPages.toLocaleString()}
              </span>
              <button
                type="button"
                disabled={page >= totalPages || isLoading}
                onClick={() => handleSearch(page + 1)}
                className="p-2 rounded-xl bg-card border border-border hover:bg-zinc-800 text-zinc-300 disabled:opacity-40 transition-colors"
                title="Next Page"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {games.map((game) => (
              <GameCard key={game.id} game={game} />
            ))}
          </div>

          {/* Bottom Pagination Bar */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-6 border-t border-border/60">
              <button
                type="button"
                disabled={page <= 1 || isLoading}
                onClick={() => handleSearch(page - 1)}
                className="px-4 py-2 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-300 disabled:opacity-40 flex items-center gap-1.5 transition-colors"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span>Previous</span>
              </button>

              <span className="text-xs text-zinc-400 font-mono">
                Page {page} of {totalPages.toLocaleString()}
              </span>

              <button
                type="button"
                disabled={page >= totalPages || isLoading}
                onClick={() => handleSearch(page + 1)}
                className="px-4 py-2 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-300 disabled:opacity-40 flex items-center gap-1.5 transition-colors"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function GameSearchPage() {
  return (
    <Suspense fallback={<div className="p-10 text-center text-xs text-zinc-500">Loading catalog...</div>}>
      <SearchContent />
    </Suspense>
  );
}
