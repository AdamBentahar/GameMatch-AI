'use client';

import React, { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import {
  Sparkles,
  Heart,
  Scale,
  Calendar,
  Layers,
  Building,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  ArrowLeft,
  ShieldCheck,
  Gamepad2,
  Clock,
  ExternalLink,
  Globe,
  BotMessageSquare,
} from 'lucide-react';
import { Game, TasteProfile, AIExplanationPayload, GameMediaGallery, GameEnrichmentStatus } from '@/lib/types';
import { ScoreBadge } from '@/components/ui/ScoreBadge';
import { StarRating } from '@/components/ui/StarRating';
import { DimensionRadar } from '@/components/ui/DimensionRadar';
import { ScreenshotGallery } from '@/components/ui/ScreenshotGallery';
import { GameCard } from '@/components/ui/GameCard';
import { getGameImageUrl } from '@/lib/media';
import { api } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';
import { normalizeExternalUrl } from '@/lib/urls';

export default function GameDetailsPage() {
  const params = useParams();
  const router = useRouter();
  const idOrSlug = params.id as string;
  const { user } = useAuth();

  const [game, setGame] = useState<Game | null>(null);
  const [mediaGallery, setMediaGallery] = useState<GameMediaGallery | null>(null);
  const [enrichmentStatus, setEnrichmentStatus] = useState<GameEnrichmentStatus | null>(null);
  const [matchData, setMatchData] = useState<{
    score: number;
    confidence: number;
    confidence_label: string;
    positive_dimensions: any[];
    negative_dimensions: any[];
    explanation: AIExplanationPayload;
  } | null>(null);
  const [tasteProfile, setTasteProfile] = useState<TasteProfile | null>(null);
  const [isWishlisted, setIsWishlisted] = useState(false);
  const [userRating, setUserRating] = useState<number | null>(null);
  const [similarGames, setSimilarGames] = useState<Game[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [includeSpoilers, setIncludeSpoilers] = useState(false);
  const [coverFailed, setCoverFailed] = useState(false);
  const [bannerFailed, setBannerFailed] = useState(false);

  useEffect(() => {
    let isMounted = true;

    async function loadGameDetails() {
      setIsLoading(true);
      try {
        const gameRes = await api.getGameByIdOrSlug(idOrSlug);
        if (!isMounted) return;
        setGame(gameRes);

        // Telemetry: Log view_details event
        api.logInteraction(gameRes.id, 'view_details');

        // Check enrichment status
        try {
          const status = await api.getGameStatus(gameRes.id);
          if (isMounted) setEnrichmentStatus(status);
        } catch {}

        // Fetch rich media gallery and personalization in parallel
        const promises: Promise<any>[] = [api.getGameMedia(gameRes.id)];

        if (user) {
          promises.push(api.getGameExplanation(gameRes.id, includeSpoilers));
          promises.push(api.getTasteProfile());
          promises.push(api.getWishlist());
          promises.push(api.getUserRatings());
        }

        const results = await Promise.all(promises);
        if (isMounted) {
          setMediaGallery(results[0]);
          if (user) {
            setMatchData(results[1]);
            setTasteProfile(results[2]);
            const wishlistRes = results[3];
            if (Array.isArray(wishlistRes)) {
              setIsWishlisted(wishlistRes.some((item: any) => item.game_id === gameRes.id));
            } else if (wishlistRes?.items) {
              setIsWishlisted(wishlistRes.items.some((item: any) => item.game_id === gameRes.id));
            }
            const ratingsRes = results[4];
            if (Array.isArray(ratingsRes)) {
              const matchedRating = ratingsRes.find((r: any) => r.game_id === gameRes.id);
              if (matchedRating) {
                setUserRating(matchedRating.overall_rating);
              }
            }
          }
        }

        // Fetch similar games
        try {
          const similarRes = await api.getRecommendations({
            strategy: 'because_liked',
            seed_game_id: gameRes.id,
            limit: 4,
          });
          if (isMounted && similarRes?.items?.length > 0) {
            setSimilarGames(similarRes.items.map((it) => it.game));
          } else {
            const fallbackRes = await api.getTrendingGames(5);
            if (isMounted) {
              setSimilarGames(fallbackRes.filter((g) => g.id !== gameRes.id).slice(0, 4));
            }
          }
        } catch {
          try {
            const fallbackRes = await api.getTrendingGames(5);
            if (isMounted) {
              setSimilarGames(fallbackRes.filter((g) => g.id !== gameRes.id).slice(0, 4));
            }
          } catch {}
        }
      } catch (err) {
        console.error('Failed to load game details', err);
      } finally {
        if (isMounted) setIsLoading(false);
      }
    }

    loadGameDetails();

    return () => {
      isMounted = false;
    };
  }, [idOrSlug, user, includeSpoilers]);

  // Background status polling if enrichment is pending
  useEffect(() => {
    if (!game || !enrichmentStatus || enrichmentStatus.is_ready) return;

    const interval = setInterval(async () => {
      try {
        const updatedStatus = await api.getGameStatus(game.id);
        setEnrichmentStatus(updatedStatus);

        if (updatedStatus.is_ready) {
          // Refresh media gallery silently when enriched
          const refreshedMedia = await api.getGameMedia(game.id);
          setMediaGallery(refreshedMedia);
          clearInterval(interval);
        }
      } catch {}
    }, 4000);

    return () => clearInterval(interval);
  }, [game, enrichmentStatus]);

  const handleToggleWishlist = async () => {
    if (!game) return;
    if (!user) {
      router.push('/auth/login');
      return;
    }
    try {
      if (isWishlisted) {
        await api.removeFromWishlist(game.id);
        setIsWishlisted(false);
        api.logInteraction(game.id, 'wishlist_remove');
      } else {
        await api.addToWishlist(game.id);
        setIsWishlisted(true);
        api.logInteraction(game.id, 'wishlist_add');
      }
    } catch (err) {
      console.error('Failed to toggle wishlist', err);
    }
  };

  const handleRate = async (val: number) => {
    if (!game) return;
    if (!user) {
      router.push('/auth/login');
      return;
    }
    try {
      setUserRating(val);
      await api.submitRating({ game_id: game.id, overall_rating: val });
      api.logInteraction(game.id, 'rate', { rating: val });
    } catch (err) {
      console.error('Failed to submit rating', err);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-3">
        <RefreshCw className="w-8 h-8 text-indigo-400 animate-spin" />
        <p className="text-xs text-zinc-400">Loading game profile & media gallery...</p>
      </div>
    );
  }

  if (!game) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center gap-4">
        <h2 className="text-xl font-bold text-white">Game Not Found</h2>
        <Link href="/games/search" className="text-xs text-indigo-400 font-semibold">
          ← Back to Catalog
        </Link>
      </div>
    );
  }

  const primaryCoverUrl = !coverFailed ? getGameImageUrl(mediaGallery?.cover || game.cover_image, 'medium') : null;
  const heroBannerUrl = !bannerFailed ? getGameImageUrl(mediaGallery?.background || game.banner_image || game.cover_image, 'large') : null;

  const screenshotItems = mediaGallery?.screenshots && mediaGallery.screenshots.length > 0
    ? mediaGallery.screenshots
    : game.game_metadata?.screenshots || [];

  const rawSteam = game.store_links?.steam;
  const steamUrl = rawSteam ? normalizeExternalUrl(rawSteam) : null;
  const websiteUrl = game.website ? normalizeExternalUrl(game.website) : null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-10">
      {/* Top Navigation & Status Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => router.back()}
          className="inline-flex items-center gap-1.5 text-xs text-zinc-400 hover:text-white font-semibold transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back</span>
        </button>

        {/* Live Enrichment Status Banner if incomplete */}
        {enrichmentStatus && !enrichmentStatus.is_ready && (
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-semibold animate-pulse">
            <RefreshCw className="w-3.5 h-3.5 animate-spin text-amber-400" />
            <span>Enriching authentic store metadata & 1080p screenshots... ({enrichmentStatus.quality_score}% complete)</span>
          </div>
        )}
      </div>

      {/* Hero Banner with Cover Artwork and Key Info */}
      <div className="relative rounded-3xl bg-card border border-border/80 overflow-hidden shadow-2xl">
        {/* Banner backdrop */}
        <div className="relative h-72 sm:h-96 w-full overflow-hidden bg-zinc-950">
          {heroBannerUrl ? (
            <Image
              src={heroBannerUrl}
              alt={game.title}
              fill
              priority
              className="object-cover object-center filter blur-[1px] opacity-40 transition-opacity"
              onError={() => setBannerFailed(true)}
            />
          ) : (
            <div className="w-full h-full bg-zinc-950" />
          )}
          <div className="absolute inset-0 bg-gradient-to-t from-card via-card/70 to-transparent" />
        </div>

        {/* Floating Content over Hero */}
        <div className="relative -mt-36 p-6 sm:p-10 flex flex-col md:flex-row gap-8 items-start">
          {/* Cover Artwork */}
          <div className="relative w-48 sm:w-56 aspect-[3/4] rounded-2xl overflow-hidden shadow-2xl border border-white/10 shrink-0 bg-zinc-900 flex items-center justify-center">
            {primaryCoverUrl ? (
              <Image
                src={primaryCoverUrl}
                alt={game.title}
                fill
                priority
                className="object-cover"
                onError={() => setCoverFailed(true)}
              />
            ) : (
              <div className="p-4 text-center">
                <span className="text-xs font-semibold text-zinc-500">No cover available</span>
              </div>
            )}
          </div>

          {/* Title & Metadata */}
          <div className="flex flex-col flex-grow gap-4">
            <div className="flex flex-wrap items-center gap-2">
              {(game.genres || []).map((g) => (
                <span
                  key={g}
                  className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-500/15 border border-indigo-500/30 text-indigo-300"
                >
                  {g}
                </span>
              ))}
              {game.gameplay_modes && game.gameplay_modes.length > 0 && (
                <span className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 flex items-center gap-1">
                  <Gamepad2 className="w-3 h-3" />
                  {game.gameplay_modes.join(', ')}
                </span>
              )}
              {game.content_rating && (
                <span className="px-2 py-0.5 rounded text-xs font-bold bg-zinc-800 text-zinc-300">
                  ESRB: {game.content_rating}
                </span>
              )}
            </div>

            <h1 className="text-3xl sm:text-4xl font-black text-white tracking-tight">
              {game.title}
            </h1>

            {game.short_description && (
              <p className="text-sm font-medium text-zinc-300 italic max-w-2xl leading-relaxed">
                &ldquo;{game.short_description}&rdquo;
              </p>
            )}

            <div className="flex flex-wrap items-center gap-6 text-xs text-zinc-400 pt-2 border-t border-border/60">
              {game.developer && (
                <div className="flex items-center gap-1.5">
                  <Building className="w-4 h-4 text-zinc-500" />
                  <span>Dev: <strong className="text-zinc-200">{game.developer}</strong></span>
                </div>
              )}
              {game.release_date && (
                <div className="flex items-center gap-1.5">
                  <Calendar className="w-4 h-4 text-zinc-500" />
                  <span>Released: <strong className="text-zinc-200">{new Date(game.release_date).toLocaleDateString()}</strong></span>
                </div>
              )}
              {game.playtime_main_hours && (
                <div className="flex items-center gap-1.5">
                  <Clock className="w-4 h-4 text-zinc-500" />
                  <span>Story: <strong className="text-zinc-200">~{game.playtime_main_hours}h</strong></span>
                </div>
              )}
              <div className="text-base font-bold text-white ml-auto">
                {typeof game.base_price === 'number'
                  ? game.base_price === 0
                    ? 'Free to Play'
                    : `$${game.base_price.toFixed(2)}`
                  : 'Price Not Available'}
              </div>
            </div>

            {/* Actions Bar */}
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={handleToggleWishlist}
                className={`px-4 py-2.5 rounded-xl border text-xs font-semibold flex items-center gap-2 transition-all ${
                  isWishlisted
                    ? 'bg-rose-500/20 border-rose-500/50 text-rose-300'
                    : 'bg-card border-border hover:bg-zinc-800 text-zinc-300 hover:text-white'
                }`}
              >
                <Heart className={`w-4 h-4 ${isWishlisted ? 'fill-rose-400 text-rose-400' : ''}`} />
                <span>{isWishlisted ? 'Wishlisted' : 'Add to Wishlist'}</span>
              </button>

              <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-card border border-border">
                <span className="text-xs text-zinc-400 font-medium">Your Rating:</span>
                <StarRating
                  key={userRating}
                  initialRating={userRating || 0}
                  onRate={handleRate}
                  size="sm"
                />
              </div>

              <Link
                href={`/compare?ids=${game.id}`}
                className="px-4 py-2.5 rounded-xl bg-card border border-border hover:bg-zinc-800 text-xs font-semibold text-zinc-300 hover:text-white flex items-center gap-2 transition-all"
              >
                <Scale className="w-4 h-4" />
                <span>Compare</span>
              </Link>

              <Link
                href={`/chat?gameId=${game.id}`}
                className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 hover:from-indigo-500 hover:to-cyan-500 text-xs font-bold text-white flex items-center gap-2 transition-all shadow-glow hover:scale-105"
              >
                <BotMessageSquare className="w-4 h-4" />
                <span>Ask GameMatch AI</span>
              </Link>

              {steamUrl && (
                <a
                  href={steamUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-4 py-2.5 rounded-xl bg-zinc-900 border border-zinc-700 hover:border-indigo-500 text-xs font-semibold text-zinc-300 hover:text-white flex items-center gap-2 transition-all"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  <span>View on Steam</span>
                </a>
              )}

              {websiteUrl && (
                <a
                  href={websiteUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-4 py-2.5 rounded-xl bg-zinc-900 border border-zinc-700 hover:border-indigo-500 text-xs font-semibold text-zinc-300 hover:text-white flex items-center gap-2 transition-all"
                >
                  <Globe className="w-3.5 h-3.5" />
                  <span>Official Website</span>
                </a>
              )}
            </div>
          </div>

          {/* Large Hero Score Badge (if logged in) */}
          {matchData && (
            <div className="shrink-0 self-center md:self-start">
              <ScoreBadge
                score={matchData.score}
                confidence={matchData.confidence}
                confidenceLabel={matchData.confidence_label}
                size="hero"
              />
            </div>
          )}
        </div>
      </div>

      {/* Main Analysis Grid */}
      <div className="grid lg:grid-cols-3 gap-8 items-start">
        {/* Left 2 Columns: Description, Screenshots Gallery, & AI Breakdown */}
        <div className="lg:col-span-2 flex flex-col gap-8">
          {/* About / Synopsis */}
          <div className="p-6 rounded-3xl bg-card border border-border/80 flex flex-col gap-4">
            <h2 className="text-base font-bold text-white tracking-tight">
              About {game.title}
            </h2>
            <p className="text-xs sm:text-sm text-zinc-300 leading-relaxed whitespace-pre-line">
              {game.description || 'No detailed description available.'}
            </p>

            {game.storyline && game.storyline !== game.description && (
              <div className="mt-2 pt-3 border-t border-border/60">
                <h3 className="text-xs font-bold uppercase tracking-wider text-indigo-400 mb-1.5">
                  Storyline & Lore
                </h3>
                <p className="text-xs sm:text-sm text-zinc-400 leading-relaxed whitespace-pre-line">
                  {game.storyline}
                </p>
              </div>
            )}

            {/* Tags */}
            {game.tags && game.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-3 border-t border-border/60">
                {game.tags.map((tag) => (
                  <span
                    key={tag}
                    className="px-2.5 py-1 rounded-md text-[11px] font-medium bg-zinc-900 border border-zinc-800 text-zinc-400"
                  >
                    #{tag}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Gameplay Screenshot Gallery (Authentic 1080p Screenshots) */}
          <div className="p-6 rounded-3xl bg-card border border-border/80 shadow-xl">
            <ScreenshotGallery
              screenshots={screenshotItems}
              gameTitle={game.title}
            />
          </div>

          {/* "Why We Recommend This Game For You" */}
          {matchData ? (
            <div className="p-6 md:p-8 rounded-3xl bg-gradient-to-br from-indigo-950/30 via-card to-card border border-indigo-500/30 shadow-xl flex flex-col gap-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-indigo-400" />
                  <h2 className="text-lg font-bold text-white tracking-tight">
                    Why We Recommend {game.title} For You
                  </h2>
                </div>
                <span className="inline-flex items-center gap-1 text-xs text-emerald-400 font-semibold bg-emerald-500/10 px-2.5 py-1 rounded-lg border border-emerald-500/20">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Deterministic Alignment
                </span>
              </div>

              {/* Natural language AI narrative */}
              <div className="p-4 rounded-2xl bg-black/40 border border-white/5 text-sm text-zinc-200 leading-relaxed italic">
                &ldquo;{matchData.explanation.summary}&rdquo;
              </div>

              {/* Positive Strengths */}
              <div className="flex flex-col gap-2">
                <div className="text-xs font-bold uppercase tracking-wider text-emerald-400 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Key Strengths for Your Taste Profile</span>
                </div>
                <div className="grid sm:grid-cols-2 gap-2">
                  {matchData.explanation.why_match.map((item, idx) => (
                    <div key={idx} className="p-3 rounded-xl bg-zinc-900/80 border border-emerald-500/20 text-xs text-zinc-300">
                      {item}
                    </div>
                  ))}
                </div>
              </div>

              {/* Potential Mismatches / Caveats */}
              {matchData.explanation.potential_mismatch && matchData.explanation.potential_mismatch.length > 0 && (
                <div className="flex flex-col gap-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-rose-400 flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4" />
                    <span>Things to Consider</span>
                  </div>
                  <div className="grid sm:grid-cols-2 gap-2">
                    {matchData.explanation.potential_mismatch.map((item, idx) => (
                      <div key={idx} className="p-3 rounded-xl bg-zinc-900/80 border border-rose-500/20 text-xs text-zinc-300">
                        {item}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="p-6 rounded-3xl bg-card border border-border/80 flex flex-col items-center justify-center text-center gap-2">
              <Sparkles className="w-6 h-6 text-indigo-400" />
              <h3 className="text-sm font-bold text-white">Log in to view personalized match analysis</h3>
              <p className="text-xs text-zinc-400 max-w-sm">
                Get explainable match percentages and breakdown bars comparing {game.title} against your 11-D taste profile.
              </p>
            </div>
          )}
        </div>

        {/* Right Column: 11-D Radar, Game Specs & Community */}
        <div className="flex flex-col gap-6">
          {/* 11-Dimensional Radar / Vector Analysis */}
          <div className="p-6 rounded-3xl bg-card border border-border/80 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-400" />
                <h3 className="text-sm font-bold text-white tracking-tight">
                  11-D Dimensional Profile
                </h3>
              </div>
              <span className="text-[10px] text-zinc-500 font-mono">v{game.game_metadata?.vector_version || '2.0'}</span>
            </div>

            <div className="w-full flex justify-center py-2">
              <DimensionRadar
                dimensions={
                  tasteProfile?.dimensions ||
                  Object.entries(game.feature_vector || {}).map(([k, v]) => ({
                    dimension_key: k,
                    display_name: k.split('_').map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(' '),
                    score: user?.preference_vector?.[k] ?? 0.5,
                    weight: 1.0,
                    description: '',
                    low_label: 'Low',
                    high_label: 'High',
                  }))
                }
                comparisonVector={game.feature_vector}
                comparisonTitle={game.title}
                size={320}
              />
            </div>

            <p className="text-[11px] text-zinc-400 text-center leading-relaxed">
              Comparison between game feature vector (purple) and your calibrated taste vector (indigo).
            </p>
          </div>

          {/* Quick Specifications Box */}
          <div className="p-6 rounded-3xl bg-card border border-border/80 flex flex-col gap-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-400">
              Technical Specifications
            </h3>
            <div className="flex flex-col gap-2.5 text-xs">
              <div className="flex justify-between py-1 border-b border-border/40">
                <span className="text-zinc-500">Platforms</span>
                <span className="text-zinc-200 font-medium">{(game.platforms || []).join(', ') || 'N/A'}</span>
              </div>
              {game.game_engine && (
                <div className="flex justify-between py-1 border-b border-border/40">
                  <span className="text-zinc-500">Engine</span>
                  <span className="text-zinc-200 font-medium">{game.game_engine}</span>
                </div>
              )}
              {game.publisher && (
                <div className="flex justify-between py-1 border-b border-border/40">
                  <span className="text-zinc-500">Publisher</span>
                  <span className="text-zinc-200 font-medium">{game.publisher}</span>
                </div>
              )}
              {game.critic_score && (
                <div className="flex justify-between py-1 border-b border-border/40">
                  <span className="text-zinc-500">Metacritic</span>
                  <span className="text-emerald-400 font-bold">{game.critic_score} / 100</span>
                </div>
              )}
              <div className="flex justify-between py-1 border-b border-border/40">
                <span className="text-zinc-500">Quality Completeness</span>
                <span className="text-indigo-400 font-bold">{game.quality_score || 85}%</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Similar Games Row */}
      {similarGames.length > 0 && (
        <div className="flex flex-col gap-4 mt-6">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-white tracking-tight">Similar Games You Might Like</h2>
            <Link href="/recommendations" className="text-xs text-indigo-400 hover:text-indigo-300 font-semibold">
              Explore more recommendations →
            </Link>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
            {similarGames.map((simGame) => (
              <GameCard key={simGame.id} game={simGame} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
