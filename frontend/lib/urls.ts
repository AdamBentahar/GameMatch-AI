/**
 * External URL Normalization Utility
 * Validates, normalizes, and sanitizes external URLs for safe display and navigation.
 * Complies strictly with GameMatch AI safety standards.
 */

export function normalizeExternalUrl(url?: string | null): string | null {
  if (!url || typeof url !== 'string') {
    return null;
  }

  let trimmed = url.trim();
  if (!trimmed) {
    return null;
  }

  // Reject dangerous protocols
  const lower = trimmed.toLowerCase();
  if (
    lower.startsWith('javascript:') ||
    lower.startsWith('data:') ||
    lower.startsWith('vbscript:') ||
    lower.startsWith('file:')
  ) {
    return null;
  }

  // Strip accidental leading slashes (e.g. "/https://..." or "/http://...")
  while (trimmed.startsWith('/http://') || trimmed.startsWith('/https://')) {
    trimmed = trimmed.slice(1);
  }

  // Fix duplicate protocols (e.g. "https://https://", "https://http://")
  trimmed = trimmed.replace(/^(https?:\/\/)+/i, (match) => {
    return match.toLowerCase().includes('https') ? 'https://' : 'http://';
  });

  // If missing protocol, prepend https:// if it looks like a valid domain or path
  if (!/^https?:\/\//i.test(trimmed)) {
    // Prevent accidental relative paths (e.g. "games/123", "/dashboard")
    if (trimmed.startsWith('/') || !trimmed.includes('.')) {
      return null;
    }
    trimmed = `https://${trimmed}`;
  }

  try {
    const parsed = new URL(trimmed);
    if (!['http:', 'https:'].includes(parsed.protocol)) {
      return null;
    }

    // Must have a valid hostname with at least one dot or localhost
    if (!parsed.hostname || (!parsed.hostname.includes('.') && parsed.hostname !== 'localhost')) {
      return null;
    }

    // Enforce https where appropriate (all non-localhost domains)
    if (parsed.protocol === 'http:' && parsed.hostname !== 'localhost' && parsed.hostname !== '127.0.0.1') {
      parsed.protocol = 'https:';
    }

    return parsed.toString();
  } catch {
    return null;
  }
}
