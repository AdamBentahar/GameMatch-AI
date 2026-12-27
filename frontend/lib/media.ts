import { GameMediaItem } from './types';

export type ImageSize = 'thumbnail' | 'medium' | 'large' | 'original';

/**
 * Centralized game image URL resolver.
 * Handles provider-specific resolution (IGDB, RAWG, Steam) and resolution tiering.
 * Returns null if no valid media URL exists.
 */
export function getGameImageUrl(
  mediaOrUrl?: GameMediaItem | string | null,
  size: ImageSize = 'large'
): string | null {
  if (!mediaOrUrl) {
    return null;
  }

  // If already a direct string URL
  if (typeof mediaOrUrl === 'string') {
    const trimmed = mediaOrUrl.trim();
    if (!trimmed || trimmed.startsWith('data:image/svg')) return null;
    return trimmed;
  }

  // If GameMediaItem
  const media = mediaOrUrl;
  const rawUrl = media.url;
  if (!rawUrl || rawUrl.trim().startsWith('data:image/svg')) {
    return null;
  }

  // IGDB specific URL sizing
  if (media.provider === 'igdb' && rawUrl.includes('images.igdb.com')) {
    const sizeMap: Record<ImageSize, string> = {
      thumbnail: 't_thumb',
      medium: 't_cover_big',
      large: 't_1080p',
      original: 't_screenshot_huge',
    };
    const targetSize = sizeMap[size] || 't_1080p';
    return rawUrl.replace(/t_[a-zA-Z0-9_]+/, targetSize);
  }

  if (size === 'thumbnail' && media.thumbnail_url) {
    return media.thumbnail_url;
  }

  return rawUrl;
}
