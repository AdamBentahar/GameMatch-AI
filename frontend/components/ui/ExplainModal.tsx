'use client';

import React, { useState, useEffect } from 'react';
import Image from 'next/image';
import { X, Sparkles, ThumbsUp, ThumbsDown, CheckCircle2, AlertTriangle, ShieldCheck, RefreshCw } from 'lucide-react';
import { Game, RecommendationItem, AIExplanationPayload } from '@/lib/types';
import { ScoreBadge } from './ScoreBadge';
import { api } from '@/lib/api-client';

interface ExplainModalProps {
  game: Game;
  recommendation?: RecommendationItem;
  isOpen: boolean;
  onClose: () => void;
}

export function ExplainModal({ game, recommendation, isOpen, onClose }: ExplainModalProps) {
  const [explanation, setExplanation] = useState<AIExplanationPayload | null>(
    recommendation?.cached_explanation || null
  );
  const [isLoading, setIsLoading] = useState(!recommendation?.cached_explanation);
  const [includeSpoilers, setIncludeSpoilers] = useState(false);
  const [tone, setTone] = useState<'balanced' | 'concise' | 'in_depth'>('balanced');
  const [feedbackSent, setFeedbackSent] = useState<string | null>(null);

  const fetchExplanation = async () => {
    setIsLoading(true);
    try {
      const res = await api.getGameExplanation(game.id, includeSpoilers, tone);
      setExplanation(res.explanation);
    } catch (err) {
      console.error('Failed to load AI explanation', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchExplanation();
    }
  }, [isOpen, includeSpoilers, tone]);

  if (!isOpen) return null;

  const handleFeedback = async (type: string) => {
    setFeedbackSent(type);
    if (recommendation?.game_id) {
      await api.submitFeedback(recommendation.game_id, type);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-in fade-in duration-200">
      <div className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-3xl bg-card border border-border/80 shadow-2xl p-6 md:p-8 flex flex-col gap-6">
        {/* Close Button */}
        <button
          type="button"
          onClick={onClose}
          className="absolute top-5 right-5 p-2 rounded-full bg-zinc-800/80 hover:bg-zinc-700 text-zinc-400 hover:text-white transition-colors"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Header with Game Info & Match Badge */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4 pr-8">
          <div className="relative w-20 h-20 rounded-2xl overflow-hidden shrink-0 border border-border/60 bg-zinc-900">
            <Image
              src={game.cover_image}
              alt={game.title}
              fill
              className="object-cover"
            />
          </div>

          <div className="flex-grow">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400 mb-1">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Personalized Recommendation Engine</span>
            </div>
            <h2 className="text-2xl font-black text-white tracking-tight">
              {game.title}
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              {game.genres.join(' • ')}
            </p>
          </div>

          {recommendation && (
            <div className="sm:self-center shrink-0">
              <ScoreBadge
                score={recommendation.score}
                confidence={recommendation.confidence}
                confidenceLabel={recommendation.confidence_label}
                size="md"
              />
            </div>
          )}
        </div>

        {/* Deterministic Highlight Chips */}
        {recommendation && (
          <div className="p-4 rounded-2xl bg-zinc-900/60 border border-border/60 flex flex-col gap-3">
            <div className="text-xs font-bold uppercase tracking-wider text-zinc-400">
              Deterministic Mathematical Decision Breakdown
            </div>

            <div className="grid sm:grid-cols-2 gap-3">
              {/* Positive Alignments */}
              <div className="flex flex-col gap-1.5">
                <div className="text-xs font-semibold text-emerald-400 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>Key Strengths for You</span>
                </div>
                {recommendation.positive_dimensions.map((dim) => (
                  <div key={dim.dimension} className="text-xs text-zinc-300 pl-4 border-l-2 border-emerald-500/40">
                    <span className="font-semibold text-white">{dim.display_name}:</span> {dim.summary}
                  </div>
                ))}
              </div>

              {/* Negative Alignments */}
              <div className="flex flex-col gap-1.5">
                <div className="text-xs font-semibold text-rose-400 flex items-center gap-1">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  <span>Potential Friction Points</span>
                </div>
                {recommendation.negative_dimensions.length > 0 ? (
                  recommendation.negative_dimensions.map((dim) => (
                    <div key={dim.dimension} className="text-xs text-zinc-300 pl-4 border-l-2 border-rose-500/40">
                      <span className="font-semibold text-white">{dim.display_name}:</span> {dim.summary}
                    </div>
                  ))
                ) : (
                  <div className="text-xs text-zinc-500 italic pl-4">
                    No significant friction points detected.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* AI Natural Language Narrative Layer */}
        <div className="p-5 rounded-2xl bg-gradient-to-br from-indigo-950/40 via-card to-cyan-950/20 border border-indigo-500/30 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-400" />
              <h3 className="text-sm font-bold text-white">AI Plain-English Synthesis</h3>
            </div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold bg-indigo-500/20 text-indigo-300">
                <ShieldCheck className="w-3 h-3" />
                Score-Preserving
              </span>
            </div>
          </div>

          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-8 gap-3">
              <RefreshCw className="w-6 h-6 text-indigo-400 animate-spin" />
              <p className="text-xs text-zinc-400">Synthesizing personalized explanation...</p>
            </div>
          ) : explanation ? (
            <div className="flex flex-col gap-3 text-sm leading-relaxed">
              <p className="text-zinc-200 font-medium bg-black/30 p-3 rounded-xl border border-white/5">
                "{explanation.summary}"
              </p>

              {explanation.why_match && explanation.why_match.length > 0 && (
                <div className="flex flex-col gap-1.5 mt-1">
                  <div className="text-xs font-bold text-zinc-400 uppercase tracking-wider">Why it fits your profile:</div>
                  <ul className="space-y-1.5">
                    {explanation.why_match.map((item, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-xs text-zinc-300">
                        <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 mt-1.5 shrink-0" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {explanation.potential_mismatch && explanation.potential_mismatch.length > 0 && (
                <div className="flex flex-col gap-1.5 mt-1">
                  <div className="text-xs font-bold text-zinc-400 uppercase tracking-wider">What to keep in mind:</div>
                  <ul className="space-y-1.5">
                    {explanation.potential_mismatch.map((item, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-xs text-zinc-400">
                        <span className="w-1.5 h-1.5 rounded-full bg-rose-400 mt-1.5 shrink-0" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : null}
        </div>

        {/* User Recommendation Feedback */}
        <div className="flex items-center justify-between pt-2 border-t border-border/80 text-xs">
          <span className="text-zinc-400">Was this recommendation helpful?</span>
          {feedbackSent ? (
            <span className="text-emerald-400 font-semibold flex items-center gap-1">
              <CheckCircle2 className="w-4 h-4" /> Thank you for your feedback!
            </span>
          ) : (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => handleFeedback('helpful')}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white transition-colors"
              >
                <ThumbsUp className="w-3.5 h-3.5" />
                <span>Yes, spot on</span>
              </button>
              <button
                type="button"
                onClick={() => handleFeedback('not_interested')}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-white transition-colors"
              >
                <ThumbsDown className="w-3.5 h-3.5" />
                <span>Not for me</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
