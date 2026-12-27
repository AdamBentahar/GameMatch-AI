"""
Robust Text & Metadata Sanitizer.
Ensures real, clean, human-readable game text without malformed HTML entities,
broken characters, or inconsistent whitespace.
"""

import html
import re
from typing import Optional, List, Any


def sanitize_text(text: Optional[str]) -> str:
    """
    Decodes HTML entities (&quot;, &#39;, &amp;, etc.), strips residual formatting,
    and normalizes whitespace while preserving authentic paragraph structure.
    """
    if not text or not isinstance(text, str):
        return ""

    # Unescape HTML entities multiple times if doubly encoded (e.g. &amp;quot;)
    unescaped = html.unescape(text)
    if "&" in unescaped:
        unescaped = html.unescape(unescaped)

    # Clean known broken replacement characters
    cleaned = unescaped.replace("\ufffd", "").replace("", "")

    # Clean double escaped quotes or backslashes
    cleaned = cleaned.replace(r'\"', '"').replace(r"\'", "'")

    # Normalize excessive carriage returns and trailing space per line
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def sanitize_title(title: Optional[str]) -> str:
    """
    Specialized title sanitizer ensuring crisp game names without trailing quotes,
    raw entity codes, or artifacts.
    """
    if not title or not isinstance(title, str):
        return "Untitled Game"

    s = sanitize_text(title)
    # Remove leading/trailing stray quotes if mismatched
    if (s.startswith('"') and not s.endswith('"')) or (s.startswith("'") and not s.endswith("'")):
        s = s[1:].strip()
    if (s.endswith('"') and not s.startswith('"')) or (s.endswith("'") and not s.startswith("'")):
        s = s[:-1].strip()

    # Remove orphan entity suffixes like &quot; if still present
    s = re.sub(r"&(?:quot|amp|apos|lt|gt);?", "", s, flags=re.IGNORECASE).strip()
    return s or "Untitled Game"


def sanitize_list(items: Optional[List[Any]]) -> List[str]:
    """Sanitizes a list of strings (e.g. genres, tags, gameplay modes)."""
    if not items or not isinstance(items, list):
        return []
    result = []
    seen = set()
    for it in items:
        if isinstance(it, str):
            clean = sanitize_text(it)
            if clean and clean.lower() not in seen:
                seen.add(clean.lower())
                result.append(clean)
    return result
