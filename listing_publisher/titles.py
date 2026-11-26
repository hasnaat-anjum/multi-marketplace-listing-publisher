"""Per-channel title optimizer.

Rewrites a master title to fit each marketplace's character limit:
filler words are dropped first, search keywords are kept, the
remaining words are reordered keyword-first, and the title is never
cut mid-word. The optimizer reports exactly what it dropped, so the
seller can see what was lost.
"""

from __future__ import annotations

import re

from .channels import get_channel

# Words that add no search value and are dropped first when a title
# must shrink. "brand new" is dropped only when the condition already
# says the item is new — the condition field carries that meaning.
FILLER_WORDS = {
    "amazing", "awesome", "great", "fantastic", "incredible", "beautiful",
    "gorgeous", "lovely", "nice", "look", "check", "out", "wow", "best",
    "super", "very", "really", "just", "free", "hot",
    "rare", "must", "see", "deal", "sale", "cheap", "quality", "perfect",
}

# Phrases (as word sequences) dropped as a unit before single words.
FILLER_PHRASES = (
    ("brand", "new"),
    ("check", "it", "out"),
    ("must", "see"),
    ("look", "at", "this"),
)


def _words(title: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'&.-]*", title)


def _join(words: list[str]) -> str:
    return " ".join(words)


def _drop_filler_phrases(words: list[str], condition: str) -> list[str]:
    """Remove filler phrases; "brand new" only when condition is new."""
    lowered = [w.lower() for w in words]
    result: list[str] = []
    index = 0
    while index < len(words):
        dropped = False
        for phrase in FILLER_PHRASES:
            if phrase == ("brand", "new") and condition != "new":
                continue
            if tuple(lowered[index:index + len(phrase)]) == phrase:
                index += len(phrase)
                dropped = True
                break
        if not dropped:
            result.append(words[index])
            index += 1
    return result


def _drop_filler_words(words: list[str]) -> tuple[list[str], list[str]]:
    """Drop filler words, keeping the rest in order.

    Returns (kept, dropped). Keyword words are never filler-dropped
    by the caller — see ``optimize_title``.
    """
    kept, dropped = [], []
    for word in words:
        if word.lower() in FILLER_WORDS:
            dropped.append(word)
        else:
            kept.append(word)
    return kept, dropped


def optimize_title(
    master_title: str,
    channel_slug: str,
    keywords: list[str] | None = None,
    condition: str = "good",
) -> dict:
    """Rewrite ``master_title`` for one channel.

    Returns a dict with ``title`` (the optimized title), ``dropped``
    (words removed, in order), ``limit`` (the channel's limit),
    ``length`` (the optimized title's length) and ``fits`` (bool).

    Order of operations: drop filler phrases, drop filler words,
    reorder keyword-first, then — only if still too long — drop
    non-keyword words from the end, one at a time, until it fits.
    A title is never cut mid-word.
    """
    profile = get_channel(channel_slug)
    limit = int(profile["title_limit"])
    keywords = [k.strip().lower() for k in (keywords or []) if k.strip()]
    keyword_words: set[str] = set()
    for keyword in keywords:
        keyword_words.update(w.lower() for w in _words(keyword))

    words = _words(master_title)
    words = _drop_filler_phrases(words, condition)
    # Filler-drop, but never drop a word that is one of the keywords.
    kept, dropped = [], []
    for word in words:
        if word.lower() in FILLER_WORDS and word.lower() not in keyword_words:
            dropped.append(word)
        else:
            kept.append(word)
    words = kept

    # Keyword-first reorder: keyword words first (in original order),
    # then the rest (in original order). Stable, so nothing is lost.
    if keyword_words:
        first = [w for w in words if w.lower() in keyword_words]
        rest = [w for w in words if w.lower() not in keyword_words]
        words = first + rest

    # Shrink from the end, dropping non-keyword words first.
    while len(_join(words)) > limit and words:
        removable = [
            i for i, w in enumerate(words) if w.lower() not in keyword_words
        ]
        if removable:
            drop_at = removable[-1]
        else:
            drop_at = len(words) - 1
        dropped.append(words.pop(drop_at))

    title = _join(words)
    return {
        "title": title,
        "dropped": dropped,
        "limit": limit,
        "length": len(title),
        "fits": len(title) <= limit,
    }


def title_score(
    title: str,
    channel_slug: str,
    keywords: list[str] | None = None,
) -> dict:
    """Score a title 0-100 for one channel.

    Points: fits the limit (40), length in the channel's sweet spot
    (20), keywords present (20), no filler words (10), no ALL-CAPS
    shouting (10). Returns ``{"score", "grade", "notes"}``.
    """
    profile = get_channel(channel_slug)
    limit = int(profile["title_limit"])
    keywords = [k.strip().lower() for k in (keywords or []) if k.strip()]
    score = 0
    notes: list[str] = []
    length = len(title)

    if length <= limit:
        score += 40
    else:
        notes.append(f"title is {length - limit} characters over the {limit} limit")
    sweet_min = min(40, limit // 2)
    if sweet_min <= length <= limit:
        score += 20
    elif length < sweet_min:
        notes.append("title is short — add brand, size or key features")
    words = _words(title)
    lowered = [w.lower() for w in words]
    if keywords:
        present = sum(
            1 for k in keywords
            if any(kw in lowered for kw in _words(k))
        )
        score += round(20 * present / len(keywords))
        if present < len(keywords):
            missing = [
                k for k in keywords
                if not any(kw in lowered for kw in _words(k))
            ]
            notes.append(f"missing keywords: {', '.join(missing)}")
    else:
        score += 10  # no keywords to miss
        notes.append("no keywords set — add some to improve search")
    filler = [w for w in words if w.lower() in FILLER_WORDS]
    if not filler:
        score += 10
    else:
        notes.append(f"filler words to drop: {', '.join(sorted(set(filler)))}")
    if title and title == title.upper() and any(c.isalpha() for c in title):
        notes.append("title is ALL CAPS — marketplaces penalise shouting")
    else:
        score += 10
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"
    return {"score": min(score, 100), "grade": grade, "notes": notes}
