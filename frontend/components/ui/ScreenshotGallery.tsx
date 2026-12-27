'use client';

import React, { useState, useEffect, useCallback } from 'react';
import Image from 'next/image';
import {
  ChevronLeft,
  ChevronRight,
  Maximize2,
  X,
  Layers,
  Image as ImageIcon,
} from 'lucide-react';
import { GameMediaItem } from '@/lib/types';
import { getGameImageUrl } from '@/lib/media';

interface ScreenshotGalleryProps {
  screenshots: GameMediaItem[] | string[];
  gameTitle: string;
}

export function ScreenshotGallery({ screenshots, gameTitle }: ScreenshotGalleryProps) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [isLightboxOpen, setIsLightboxOpen] = useState(false);
  const [imageErrorMap, setImageErrorMap] = useState<Record<number, boolean>>({});

  // Normalize list of items
  const items: Array<{ url: string; thumbUrl: string; width?: number; height?: number }> = (
    screenshots && screenshots.length > 0 ? screenshots : []
  )
    .map((item) => {
      if (typeof item === 'string') {
        const direct = getGameImageUrl(item, 'large');
        return direct ? { url: direct, thumbUrl: direct } : null;
      }
      const large = getGameImageUrl(item, 'large');
      const thumb = getGameImageUrl(item, 'thumbnail') || large;
      return large ? { url: large, thumbUrl: thumb || large, width: item.width, height: item.height } : null;
    })
    .filter((x): x is { url: string; thumbUrl: string; width?: number; height?: number } => x !== null);

  const total = items.length;

  const handleNext = useCallback(() => {
    if (total <= 1) return;
    setSelectedIndex((prev) => (prev + 1) % total);
  }, [total]);

  const handlePrev = useCallback(() => {
    if (total <= 1) return;
    setSelectedIndex((prev) => (prev - 1 + total) % total);
  }, [total]);

  // Keyboard navigation for Lightbox
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isLightboxOpen) return;
      if (e.key === 'Escape') {
        setIsLightboxOpen(false);
      } else if (e.key === 'ArrowRight') {
        handleNext();
      } else if (e.key === 'ArrowLeft') {
        handlePrev();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isLightboxOpen, handleNext, handlePrev]);

  if (total === 0) {
    return (
      <div className="p-8 rounded-3xl bg-card border border-border/80 flex flex-col items-center justify-center text-center gap-3">
        <ImageIcon className="w-8 h-8 text-zinc-600" />
        <span className="text-xs font-semibold text-zinc-500">No gameplay screenshots available</span>
        <span className="text-[10px] text-zinc-600">This title has no media provided by the store.</span>
      </div>
    );
  }

  const currentItem = items[selectedIndex];
  const isCurrentFailed = imageErrorMap[selectedIndex];

  return (
    <div className="flex flex-col gap-4 w-full">
      {/* Gallery Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-indigo-400" />
          <h2 className="text-base font-bold text-white tracking-tight">
            Gameplay Screenshots & Media
          </h2>
        </div>
        <span className="text-xs text-zinc-400 font-mono">
          {selectedIndex + 1} / {total}
        </span>
      </div>

      {/* Featured Large Screenshot (Desktop & Main View) */}
      <div
        onClick={() => !isCurrentFailed && setIsLightboxOpen(true)}
        className="group relative aspect-[16/9] w-full rounded-2xl overflow-hidden bg-zinc-950 border border-border/80 shadow-2xl cursor-pointer"
      >
        {!isCurrentFailed ? (
          <Image
            src={currentItem.url}
            alt={`${gameTitle} screenshot ${selectedIndex + 1}`}
            fill
            priority={selectedIndex === 0}
            className="object-cover transition-transform duration-500 group-hover:scale-105"
            onError={() => setImageErrorMap((prev) => ({ ...prev, [selectedIndex]: true }))}
          />
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center bg-zinc-950 text-zinc-500 text-xs">
            <span>Screenshot unavailable</span>
          </div>
        )}

        {/* Hover overlay hint */}
        {!isCurrentFailed && (
          <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-2 text-white font-semibold text-xs backdrop-blur-[2px]">
            <Maximize2 className="w-5 h-5 text-indigo-300" />
            <span>Click to view fullscreen</span>
          </div>
        )}

        {/* Desktop Quick Nav Overlay Arrows */}
        {total > 1 && (
          <>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                handlePrev();
              }}
              className="absolute left-3 top-1/2 -translate-y-1/2 p-2 rounded-full bg-black/60 hover:bg-indigo-600 text-white backdrop-blur-md opacity-0 group-hover:opacity-100 transition-all shadow-lg"
              title="Previous Screenshot"
            >
              <ChevronLeft className="w-5 h-5" />
            </button>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                handleNext();
              }}
              className="absolute right-3 top-1/2 -translate-y-1/2 p-2 rounded-full bg-black/60 hover:bg-indigo-600 text-white backdrop-blur-md opacity-0 group-hover:opacity-100 transition-all shadow-lg"
              title="Next Screenshot"
            >
              <ChevronRight className="w-5 h-5" />
            </button>
          </>
        )}
      </div>

      {/* Thumbnail Strip / Carousel */}
      {total > 1 && (
        <div className="flex items-center gap-3 overflow-x-auto pb-2 scrollbar-thin scrollbar-thumb-zinc-800">
          {items.map((item, idx) => {
            const isSelected = idx === selectedIndex;
            const isFailed = imageErrorMap[idx];

            return (
              <button
                key={idx}
                type="button"
                onClick={() => setSelectedIndex(idx)}
                className={`relative shrink-0 w-24 sm:w-28 aspect-[16/9] rounded-xl overflow-hidden border transition-all ${
                  isSelected
                    ? 'border-indigo-500 ring-2 ring-indigo-500/50 scale-105 shadow-glow'
                    : 'border-border/80 opacity-60 hover:opacity-100 hover:border-zinc-500'
                }`}
              >
                {!isFailed ? (
                  <Image
                    src={item.thumbUrl}
                    alt={`Thumbnail ${idx + 1}`}
                    fill
                    className="object-cover"
                    onError={() => setImageErrorMap((prev) => ({ ...prev, [idx]: true }))}
                  />
                ) : (
                  <div className="w-full h-full bg-zinc-900 flex items-center justify-center text-[10px] text-zinc-500">
                    Failed
                  </div>
                )}
              </button>
            );
          })}
        </div>
      )}

      {/* Fullscreen Lightbox Modal */}
      {isLightboxOpen && !isCurrentFailed && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 bg-black/95 backdrop-blur-xl flex flex-col items-center justify-between p-4 sm:p-6 animate-in fade-in duration-200"
        >
          {/* Lightbox Header */}
          <div className="w-full max-w-7xl flex items-center justify-between text-white">
            <div className="flex flex-col">
              <span className="text-xs text-indigo-400 font-semibold">{gameTitle}</span>
              <span className="text-sm font-bold">
                Screenshot {selectedIndex + 1} of {total}
              </span>
            </div>

            <button
              type="button"
              onClick={() => setIsLightboxOpen(false)}
              className="p-2.5 rounded-full bg-zinc-800/80 hover:bg-zinc-700 text-zinc-300 hover:text-white transition-colors"
              title="Close (Esc)"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Main Stage Image in Lightbox */}
          <div className="relative w-full max-w-6xl flex-grow flex items-center justify-center my-4">
            <div className="relative w-full h-[65vh] sm:h-[75vh]">
              <Image
                src={currentItem.url}
                alt={`${gameTitle} fullscreen view`}
                fill
                className="object-contain"
                priority
              />
            </div>

            {/* Navigation Arrows */}
            {total > 1 && (
              <>
                <button
                  type="button"
                  onClick={handlePrev}
                  className="absolute left-2 sm:left-4 p-3 rounded-full bg-zinc-900/80 hover:bg-indigo-600 text-white border border-white/10 backdrop-blur-md transition-all shadow-2xl"
                  title="Previous (Left Arrow)"
                >
                  <ChevronLeft className="w-6 h-6" />
                </button>
                <button
                  type="button"
                  onClick={handleNext}
                  className="absolute right-2 sm:right-4 p-3 rounded-full bg-zinc-900/80 hover:bg-indigo-600 text-white border border-white/10 backdrop-blur-md transition-all shadow-2xl"
                  title="Next (Right Arrow)"
                >
                  <ChevronRight className="w-6 h-6" />
                </button>
              </>
            )}
          </div>

          {/* Bottom Thumbnail Strip in Lightbox */}
          {total > 1 && (
            <div className="w-full max-w-4xl flex items-center justify-center gap-2 overflow-x-auto pb-2">
              {items.map((item, idx) => {
                const isSelected = idx === selectedIndex;
                const isFailed = imageErrorMap[idx];

                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setSelectedIndex(idx)}
                    className={`relative shrink-0 w-16 sm:w-20 aspect-[16/9] rounded-lg overflow-hidden border transition-all ${
                      isSelected
                        ? 'border-indigo-500 ring-2 ring-indigo-500/80 scale-105'
                        : 'border-white/20 opacity-50 hover:opacity-90'
                    }`}
                  >
                    {!isFailed ? (
                      <Image
                        src={item.thumbUrl}
                        alt={`Thumbnail ${idx + 1}`}
                        fill
                        className="object-cover"
                      />
                    ) : (
                      <div className="w-full h-full bg-zinc-900" />
                    )}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
