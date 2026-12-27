'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { Heart, RefreshCw, Compass, ArrowRight, Trash2 } from 'lucide-react';
import { Game } from '@/lib/types';
import { GameCard } from '@/components/ui/GameCard';
import { api } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';

interface WishlistItem {
  id: string;
  game_id: string;
  notify_on_sale: boolean;
  target_price?: number;
  game?: Game;
  created_at: string;
}

export default function WishlistPage() {
  const { user, isLoading: authLoading } = useAuth();
  const [items, setItems] = useState<WishlistItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const loadWishlist = async () => {
    if (!user) return;
    setIsLoading(true);
    try {
      const data = await api.getWishlist();
      setItems(data);
    } catch (err) {
      console.error('Failed to load wishlist', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (user) {
      loadWishlist();
    } else if (!authLoading) {
      setIsLoading(false);
    }
  }, [user, authLoading]);

  const handleRemove = async (gameId: string) => {
    try {
      await api.removeFromWishlist(gameId);
      setItems((prev) => prev.filter((item) => item.game_id !== gameId && item.game?.id !== gameId));
    } catch (err) {
      console.error('Failed to remove from wishlist', err);
    }
  };

  if (authLoading || (user && isLoading)) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center gap-3">
        <RefreshCw className="w-8 h-8 text-rose-400 animate-spin" />
        <p className="text-xs text-zinc-400">Loading your wishlist & price alerts...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="max-w-md mx-auto px-4 py-20 flex flex-col items-center text-center gap-6">
        <div className="w-16 h-16 rounded-2xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-400">
          <Heart className="w-8 h-8" />
        </div>
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight">Your Wishlist</h1>
          <p className="text-xs sm:text-sm text-zinc-400 mt-2">
            Sign in to track price drops, save games for later, and enhance your personalized recommendations.
          </p>
        </div>
        <div className="w-full flex flex-col gap-3">
          <GoogleSignInButton variant="primary" />
          <Link
            href="/auth/login"
            className="w-full py-2.5 px-4 rounded-xl font-bold text-xs bg-card border border-border/80 hover:bg-zinc-800 text-zinc-300 hover:text-white transition-colors text-center"
          >
            Log In with Email
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-semibold text-rose-400 mb-1">
            <Heart className="w-3.5 h-3.5 fill-rose-400" />
            <span>Saved Titles</span>
          </div>
          <h1 className="text-3xl font-black text-white tracking-tight">Your Wishlist</h1>
          <p className="text-xs sm:text-sm text-zinc-400 mt-1">
            {items.length} {items.length === 1 ? 'game' : 'games'} saved for future play sessions
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadWishlist}
            disabled={isLoading}
            className="px-4 py-2 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-300 hover:text-white flex items-center gap-2 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-zinc-400 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          <Link
            href="/games/search"
            className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs shadow-glow transition-all flex items-center gap-2"
          >
            <Compass className="w-3.5 h-3.5" />
            <span>Explore Catalog</span>
          </Link>
        </div>
      </div>

      {/* Wishlist Items Grid */}
      {items.length === 0 ? (
        <div className="p-12 sm:p-16 rounded-3xl bg-card border border-border/80 text-center flex flex-col items-center justify-center gap-4">
          <div className="w-14 h-14 rounded-full bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-400">
            <Heart className="w-7 h-7" />
          </div>
          <div className="flex flex-col gap-1 max-w-sm">
            <h3 className="text-base font-bold text-white">Your wishlist is currently empty</h3>
            <p className="text-xs text-zinc-400">
              Browse our catalog of over 100,000 games and click the heart icon on any game to track it here.
            </p>
          </div>
          <Link
            href="/games/search"
            className="mt-2 inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 hover:from-indigo-500 hover:to-cyan-500 text-white text-xs font-bold shadow-glow transition-all hover:scale-105"
          >
            <span>Browse Games Now</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {items.map((item) => {
            if (!item.game) return null;
            return (
              <div key={item.id} className="relative group">
                <GameCard game={item.game} initialWishlisted={true} onWishlistChange={loadWishlist} />
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
