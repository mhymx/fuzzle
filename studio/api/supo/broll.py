# SupoClip 49af82b7, desktop extraction. See LICENSE and studio/UPSTREAM.md.
from __future__ import annotations

import asyncio
import logging
import math
import os
import re
import time
import uuid
import weakref
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence
# Cutaway placement. The opening seconds stay on the speaker (and the hook
# title), and the clip ends on the speaker too.
EARLIEST_START_SECONDS = 3.0
END_GUARD_SECONDS = 1.0
MIN_CUE_SECONDS = 1.5
MAX_CUE_SECONDS = 4.0
MIN_GAP_SECONDS = 2.0
MAX_COVERAGE = 0.4
SECONDS_PER_CUE = 12.0
MAX_CUES_PER_CLIP = 4
WORD_SNAP_SECONDS = 1.0
# Spoken words around a cutaway that its footage is judged against.
CONTEXT_BEFORE_SECONDS = 5.0
CONTEXT_AFTER_SECONDS = 2.0
# --------------------------------------------------------------------------
# Relevance and tone
# --------------------------------------------------------------------------

# Footage whose description carries one of these themes is used only when the
# spoken context is about the same theme: a neutral line about a dark bedroom
# must not cut to "a depressed woman lying on bed with pills". Terms ending in
# "*" match any word they start.
SENSITIVE_THEMES: Dict[str, tuple[str, ...]] = {
    "distress": (
        "depress*", "anxi*", "lonel*", "grief", "griev*", "cry", "cries", "crying", "tears",
        "sad", "sadness", "sorrow*", "despair*", "stress", "stressed", "upset", "panic*",
        "suicid*", "frustrat*", "heartbr*", "mourn*",
    ),
    "medical": (
        "pill", "pills", "medic*", "drug*", "hospital", "hospitals", "hospitalized",
        "patient", "patients", "syringe*", "inject*",
        "surgery", "surgical", "sick*", "illness", "disease*", "overdos*", "ambulance*",
        "injur*", "wound*", "therapist*", "psychiatr*",
    ),
    "substances": (
        "alcohol*", "drunk*", "cigarett*", "smoking", "vape", "vaping", "cocaine",
        "heroin", "marijuana", "cannabis", "addict*", "hangover*",
    ),
    "violence": (
        "violen*", "blood*", "gun", "guns", "weapon*", "knife", "knives", "assault*",
        "abus*", "murder*", "kill*", "crime*", "criminal*", "arrest*", "prison*",
        "explosion*", "war", "fighting",
    ),
    "death": (
        "death", "dead", "die", "dying", "funeral*", "coffin*", "grave", "graves",
        "cemetery", "corpse*",
    ),
    "accident": ("accident*", "crash*", "disaster*", "wreck*"),
    "adult": ("sexy", "lingerie", "naked", "nude", "erotic*", "seductive*"),
}

# Words that say nothing about what footage shows, so sharing one is no match.
_GENERIC_WORDS = frozenset(
    """a an and are as at be by for from in into is it its of on or over the this to
    under up with while near off out close shot view video footage stock clip scene
    background person people man men woman women guy girl boy someone wearing holding
    using doing looking""".split()
)


def _tokens(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _content_words(text: str) -> set[str]:
    words = set()
    for token in _tokens(text):
        if token in _GENERIC_WORDS or token.isdigit():
            continue
        for suffix in ("ing", "ed", "s", "y"):
            if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                token = token[: -len(suffix)]
                break
        words.add(token)
    return words


# Second halves of compounds that still show their first word ("bed" -> "bedroom").
_COMPOUND_TAILS = frozenset({"room", "time", "side", "light", "shine", "rise", "set"})


def _same_word(a: str, b: str) -> bool:
    short, long = sorted((a, b), key=len)
    if a == b:
        return True
    if len(short) < 3 or not long.startswith(short):
        return False
    tail = long[len(short):]
    return (len(short) >= 4 and len(tail) <= 2) or tail in _COMPOUND_TAILS


def footage_description(video: Dict[str, Any]) -> str:
    """What a stock result shows: its title/alt/tags, else the slug of its page URL.

    Pexels page URLs read like ``/video/a-depressed-woman-lying-on-bed-with-pills-7279741/``.
    """
    parts = [str(video.get(key) or "") for key in ("title", "alt", "description")]
    tags = video.get("tags")
    if isinstance(tags, (list, tuple)):
        parts += [str(tag.get("name") if isinstance(tag, dict) else tag) for tag in tags if tag]
    match = re.search(r"/video/([^/?#]+)", str(video.get("url") or ""))
    if match:
        parts.append(re.sub(r"-?\d+$", "", match.group(1)).replace("-", " "))
    return " ".join(part for part in parts if part.strip())


def sensitive_themes(text: str) -> set[str]:
    themes = set()
    tokens = _tokens(text)
    for theme, terms in SENSITIVE_THEMES.items():
        for term in terms:
            if term.endswith("*"):
                hit = any(token.startswith(term[:-1]) for token in tokens)
            else:
                hit = term in tokens
            if hit:
                themes.add(theme)
                break
    return themes


def footage_relevance(video: Dict[str, Any], query: str) -> int:
    """How many of the query's descriptive words the footage's description shares."""
    described = _content_words(footage_description(video))
    return sum(1 for word in _content_words(query) if any(_same_word(word, d) for d in described))


def footage_mismatch(video: Dict[str, Any], query: str, context: str = "") -> Optional[str]:
    """Why a stock result does not fit the cue, or None when it does.

    Footage is rejected when its description brings a sensitive theme that
    neither the query nor the spoken ``context`` is about, or when it is
    described and shares no descriptive word with the query. Results without a
    description cannot be judged and are allowed.
    """
    description = footage_description(video)
    if not description:
        return None
    unwanted = sensitive_themes(description) - sensitive_themes(f"{query} {context}")
    if unwanted:
        return f"implies {', '.join(sorted(unwanted))}"
    described = _content_words(description)
    wanted = _content_words(query)
    if described and wanted and not any(_same_word(w, d) for w in wanted for d in described):
        return "off-topic"
    return None

def max_cues_for_duration(clip_duration: float) -> int:
    return max(1, min(MAX_CUES_PER_CLIP, round(clip_duration / SECONDS_PER_CUE)))


def timed_lines_from_words(words: Sequence[Dict[str, Any]], max_words: int = 8) -> str:
    """Clip transcript as short phrases, each prefixed with its start second."""
    lines: List[str] = []
    current: List[str] = []
    line_start = 0.0
    previous_end: Optional[float] = None
    for word in words:
        text = str(word.get("text") or "").strip()
        if not text:
            continue
        start = float(word.get("start") or 0.0)
        if current and (
            len(current) >= max_words
            or (previous_end is not None and start - previous_end > 0.6)
            or current[-1].endswith((".", "?", "!"))
        ):
            lines.append(f"[{line_start:.1f}] {' '.join(current)}")
            current = []
        if not current:
            line_start = max(0.0, start)
        current.append(text)
        previous_end = float(word.get("end") or start)
    if current:
        lines.append(f"[{line_start:.1f}] {' '.join(current)}")
    return "\n".join(lines)


def select_cues(
    cues: Sequence[Any],
    words: Sequence[Dict[str, Any]],
    clip_duration: float,
    max_cues: int,
) -> List[Dict[str, Any]]:
    """Validate the model's cues against the clip: snap, clamp, space, cap."""
    word_starts = sorted(
        float(word["start"]) for word in words if isinstance(word.get("start"), (int, float))
    )
    latest_end = clip_duration - END_GUARD_SECONDS
    candidates = []
    for cue in cues:
        query = " ".join(str(getattr(cue, "query", "") or "").split())[:80]
        try:
            start = float(getattr(cue, "start", 0))
            duration = float(getattr(cue, "duration", 0))
        except (TypeError, ValueError):
            continue
        if not query or not math.isfinite(start) or not math.isfinite(duration):
            continue
        # Land on the spoken word the model pointed at, a beat before it.
        nearest = min(word_starts, key=lambda s: abs(s - start), default=None)
        if nearest is not None and abs(nearest - start) <= WORD_SNAP_SECONDS:
            start = nearest - 0.1
        start = max(start, EARLIEST_START_SECONDS)
        duration = min(max(duration, MIN_CUE_SECONDS), MAX_CUE_SECONDS)
        end = min(start + duration, latest_end)
        if end - start < MIN_CUE_SECONDS:
            continue
        candidates.append(
            {
                "start": round(start, 3),
                "duration": round(end - start, 3),
                "query": query,
                "fallback_query": " ".join(str(getattr(cue, "fallback_query", "") or "").split())[:80],
            }
        )

    selected: List[Dict[str, Any]] = []
    covered = 0.0
    for cue in sorted(candidates, key=lambda c: c["start"]):
        if len(selected) >= max_cues:
            break
        if selected:
            previous = selected[-1]
            if cue["start"] < previous["start"] + previous["duration"] + MIN_GAP_SECONDS:
                continue
        if covered + cue["duration"] > clip_duration * MAX_COVERAGE:
            continue
        selected.append(cue)
        covered += cue["duration"]
    return selected


def cue_context(words: Sequence[Dict[str, Any]], start: float, duration: float) -> str:
    """What the speaker says around a cutaway, for judging its footage."""
    first, last = start - CONTEXT_BEFORE_SECONDS, start + duration + CONTEXT_AFTER_SECONDS
    return " ".join(
        str(word.get("text") or "").strip()
        for word in words
        if isinstance(word.get("start"), (int, float)) and first <= word["start"] <= last
    )
