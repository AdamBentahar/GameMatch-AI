'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { Sparkles, Heart, Scale, Plus, Check, ThumbsDown, EyeOff } from 'lucide-react';
import { Game, RecommendationItem } from '@/lib/types';
import { ScoreBadge } from './ScoreBadge';
import { StarRating } from './StarRating';
import { api } from '@/lib/api-client';

import { getGameImageUrl } from '@/lib/media';

interface GameCardProps {
  game: Game;
  recommendation?: RecommendationItem;
  onRate?: (gameId: string, rating: number) => void;
  onOpenExplain?: (game: Game, rec?: RecommendationItem) => void;
  onDismiss?: (gameId: string) => void;
  onNotInterested?: (gameId: string) => void;
  initialRating?: number;
  initialWishlisted?: boolean;
  onWishlistChange?: (gameId: string, wishlisted: boolean) => void;
}

export function GameCard({
  game,
  recommendation,
  onRate,
  onOpenExplain,
  onDismiss,
  onNotInterested,
  initialRating,
  initialWishlisted = false,
  onWishlistChange,
}: GameCardProps) {
  const [isWishlisted, setIsWishlisted] = useState(initialWishlisted);
  const [ratedValue, setRatedValue] = useState<number | undefined>(initialRating);
  const coverUrl = getGameImageUrl(game.cover_image, 'medium');
  const [imgFailed, setImgFailed] = useState(!coverUrl);

  const handleToggleWishlist = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    try {
      if (isWishlisted) {
        await api.removeFromWishlist(game.id);
        setIsWishlisted(false);
        onWishlistChange?.(game.id, false);
      } else {
        await api.addToWishlist(game.id);
        setIsWishlisted(true);
        onWishlistChange?.(game.id, true);
      }
    } catch {
      // Ignored
    }
  };

  const handleRating = async (val: number, dimRatings?: Record<string, number>) => {
    setRatedValue(val);
    if (onRate) {
      onRate(game.id, val);
    }
    try {
      await api.submitRating({
        game_id: game.id,
        overall_rating: val,
        dimension_ratings: dimRatings,
      });
    } catch (err) {
      console.error('Rating failed', err);
    }
  };

  const score = recommendation?.score;
  const confidence = recommendation?.confidence;
  const confidenceLabel = recommendation?.confidence_label;

  return (
    <div className="group relative flex flex-col rounded-2xl bg-card border border-border/80 overflow-hidden glass-panel-hover transition-all duration-300">
      {/* Cover Image Container */}
      <Link href={`/games/${game.slug || game.id}`} className="relative aspect-[16/10] w-full overflow-hidden bg-zinc-900 block">
        {!imgFailed && coverUrl ? (
          <Image
            src={coverUrl}
            alt={game.title}
            fill
            sizes="(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 33vw"
            className="object-cover object-center transition-transform duration-500 group-hover:scale-105"
            onError={() => setImgFailed(true)}
          />
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center bg-zinc-950/80 border border-zinc-800 text-center p-4">
            <span className="text-xs font-semibold text-zinc-500">No cover available</span>
            <span className="text-[10px] text-zinc-600 truncate max-w-[80%] mt-1">{game.title}</span>
          </div>
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-card via-transparent to-black/40" />



        {/* Top Badges: Score & Wishlist */}
        <div className="absolute top-3 inset-x-3 flex items-start justify-between z-10 pointer-events-none">
          <div className="pointer-events-auto">
            {score !== undefined ? (
              <ScoreBadge
                score={score}
                confidence={confidence}
                confidenceLabel={confidenceLabel}
                size="sm"
              />
            ) : game.critic_score ? (
              <span className="px-2.5 py-1 rounded-full bg-black/70 border border-white/10 text-xs font-semibold text-amber-300">
                ★ {game.critic_score}
              </span>
            ) : null}
          </div>

          <button
            type="button"
            onClick={handleToggleWishlist}
            className={`p-2 rounded-full backdrop-blur-md transition-all pointer-events-auto ${
              isWishlisted
                ? 'bg-rose-500/20 border border-rose-500/50 text-rose-400'
                : 'bg-black/60 border border-white/10 text-zinc-400 hover:text-white hover:bg-black/80'
            }`}
            title={isWishlisted ? 'Remove from wishlist' : 'Save to wishlist'}
          >
            <Heart className={`w-3.5 h-3.5 ${isWishlisted ? 'fill-rose-400' : ''}`} />
          </button>
        </div>
      </Link>

      {/* Content Area - Section 21 Hierarchy */}
      <div className="p-4 flex flex-col flex-grow justify-between gap-3">
        <div className="flex flex-col gap-1.5">
          {/* Title */}
          <Link href={`/games/${game.slug || game.id}`} className="hover:text-indigo-400 transition-colors">
            <h3 className="text-sm sm:text-base font-bold text-white tracking-tight line-clamp-1">
              {game.title}
            </h3>
          </Link>

          {/* Genre / Metadata */}
          <div className="flex items-center gap-1.5 text-xs text-zinc-400">
            <span className="text-indigo-400 font-medium">
              {(game.genres || []).slice(0, 2).join(' • ') || 'Video Game'}
            </span>
            {game.release_date && (
              <>
                <span className="text-zinc-600">•</span>
                <span className="text-zinc-500">{new Date(game.release_date).getFullYear()}</span>
              </>
            )}
          </div>

          {/* Short human-readable description */}
          <p className="text-xs text-zinc-400 line-clamp-2 leading-relaxed mt-0.5">
            {game.tagline || game.short_description || game.description || 'Description not available.'}
          </p>

          {/* Why it matches / Contributing Dimensions */}
          {recommendation && (
            <div className="mt-1 p-2 rounded-xl bg-zinc-900/70 border border-border/70 flex flex-col gap-1">
              {recommendation.recommendation_reason && (
                <p className="text-[11px] text-indigo-300 font-medium leading-tight">
                  {recommendation.recommendation_reason}
                </p>
              )}
              <div className="flex flex-wrap gap-1 pt-0.5">
                {recommendation.positive_dimensions.slice(0, 2).map((dim) => (
                  <span
                    key={dim.dimension}
                    className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/10 text-emerald-300 border border-emerald-500/20"
                  >
                    +{dim.display_name}
                  </span>
                ))}
                {recommendation.negative_dimensions.slice(0, 1).map((dim) => (
                  <span
                    key={dim.dimension}
                    className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-rose-500/10 text-rose-300 border border-rose-500/20"
                  >
                    −{dim.display_name}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Canonical Platform Availability */}
          <div className="flex flex-wrap gap-1 items-center mt-1">
            {(game.platforms || []).slice(0, 3).map((plat) => (
              <span
                key={plat}
                className="px-2 py-0.5 rounded text-[10px] font-medium bg-zinc-900 text-zinc-400 border border-border/60"
              >
                {plat}
              </span>
            ))}
            {(game.platforms || []).length > 3 && (
              <span className="px-1.5 py-0.5 rounded text-[10px] bg-zinc-900 text-zinc-500">
                +{(game.platforms || []).length - 3}
              </span>
            )}
          </div>
        </div>

        {/* Price / Score & Actions Row */}
        <div className="pt-2.5 border-t border-border/60 flex items-center justify-between gap-2">
          {/* Price & Rating */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-zinc-300">
              {game.base_price === 0
                ? 'Free to Play'
                : game.base_price != null
                ? `$${Number(game.base_price).toFixed(2)}`
                : 'Price N/A'}
            </span>
            <StarRating
              size="sm"
              initialRating={ratedValue || 0}
              onRate={handleRating}
            />
          </div>

          <div className="flex items-center gap-1">
            {/* Feedback: Not Interested */}
            {onNotInterested && (
              <button
                type="button"
                title="Not interested in this game"
                onClick={() => onNotInterested(game.id)}
                className="p-1.5 rounded-lg text-zinc-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
              >
                <ThumbsDown className="w-3.5 h-3.5" />
              </button>
            )}

            {/* Feedback: Dismiss */}
            {onDismiss && (
              <button
                type="button"
                title="Dismiss from feed"
                onClick={() => onDismiss(game.id)}
                className="p-1.5 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800 transition-colors"
              >
                <EyeOff className="w-3.5 h-3.5" />
              </button>
            )}

            {/* Why? Modal Trigger */}
            {onOpenExplain ? (
              <button
                type="button"
                onClick={() => onOpenExplain(game, recommendation)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-indigo-600/15 hover:bg-indigo-600/25 border border-indigo-500/30 text-indigo-300 text-xs font-semibold transition-colors"
              >
                <Sparkles className="w-3 h-3 text-indigo-400" />
                <span>Why?</span>
              </button>
            ) : (
              <Link
                href={`/games/${game.slug || game.id}`}
                className="text-xs font-semibold text-zinc-400 hover:text-white transition-colors"
              >
                Details →
              </Link>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
