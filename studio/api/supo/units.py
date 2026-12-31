# SupoClip 49af82b7, desktop extraction. See LICENSE and studio/UPSTREAM.md.
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal, Optional, Sequence
from .language import (
    CLAUSE_MARK_RE,
    detect_script_language,
    ends_question,
    ends_sentence,
    is_no_space,
    normalize_language_code,
    starts_lowercase,
)

# Part of the fingerprint: bump it whenever the splitting rules change, since
# cached outlines and plans store unit ids.
UNITS_VERSION = "units-v1"

Granularity = Literal["sentence", "clause"]
EndKind = Literal["sentence", "speaker", "pause", "clause", "forced", "line", "eof"]

# Sentence units longer than this are split (at a breath, a clause mark, or by force).
SENTENCE_MAX_WORDS = 40
SENTENCE_MAX_SECONDS = 20.0
# Clause units (trailers) are short enough to stop at a comma or a breath.
CLAUSE_MAX_WORDS = 14
CLAUSE_MAX_SECONDS = 7.0
CLAUSE_MARK_MIN_GAP = 0.25
CLAUSE_PAUSE_GAP = 0.5
CLAUSE_MIN_WORDS = 3
# A silence this long ends a unit even when the sentence carries on after it.
CONTINUATION_PAUSE_SECONDS = 2.5
# A forced split prefers the widest breath at least this long.
FORCE_SPLIT_MIN_GAP = 0.3
# Fragments ("So the", "And") join the next unit when it follows this closely.
FRAGMENT_MAX_WORDS = 2
FRAGMENT_MIN_CHARS_NO_SPACE = 4
FRAGMENT_MERGE_MAX_GAP = 0.3
# Analysis transcript lines are stamped in whole seconds (MM:SS).
COARSE_LINE_RESOLUTION_SECONDS = 1.0
# The listing marks silences at least this long after a unit.
LISTING_PAUSE_SECONDS = 1.5

_STARTS_SENTENCE_AFTER = {"sentence", "speaker", "eof"}
_SPEAKER_PREFIX_RE = re.compile(r"^Speaker (?P<speaker>[^:]{1,40}):\s*")
_MS_SAFE_DECIMALS = 4


@dataclass(frozen=True, slots=True)
class Word:
    """One sidecar word, in seconds, after repair_word_timings."""

    text: str
    start: float
    end: float
    speaker: Optional[str]


SENTENCE_PAUSE_BOUNDARY_SECONDS = 0.8
def _gap(words: Sequence[Word], position: int) -> float:
    """Silence between word ``position`` and the next one (0 at the end or on overlap)."""
    if position + 1 >= len(words):
        return 0.0
    return max(0.0, words[position + 1].start - words[position].end)


Piece = tuple[int, int, str]  # (w0, w1, end_kind)


def _ends_on_pause(words: Sequence[Word], position: int) -> bool:
    """A silence long enough to end a unit.

    A sentence that carries on in lowercase after the silence ("its
    disruption ⏸ of sleep.") stays one unit unless the silence is very long:
    the speaker took a breath, and the scrap after it is no place to cut.
    """
    gap = _gap(words, position)
    if gap < SENTENCE_PAUSE_BOUNDARY_SECONDS:
        return False
    return gap >= CONTINUATION_PAUSE_SECONDS or not starts_lowercase(words[position + 1].text)


def _sentence_pieces(words: Sequence[Word], language: Optional[str]) -> list[Piece]:
    pieces: list[Piece] = []
    start = 0
    for position, word in enumerate(words):
        following = words[position + 1] if position + 1 < len(words) else None
        if following is None:
            kind = "eof"
        elif ends_sentence(word.text, following.text, _gap(words, position), language):
            kind = "sentence"
        elif following.speaker is not None and following.speaker != word.speaker:
            kind = "speaker"
        elif _ends_on_pause(words, position):
            kind = "pause"
        else:
            continue
        pieces.append((start, position, kind))
        start = position + 1
    return pieces


def _too_long(words: Sequence[Word], piece: Piece, max_words: int, max_seconds: float) -> bool:
    w0, w1, _ = piece
    return w1 - w0 + 1 > max_words or words[w1].end - words[w0].start > max_seconds


def _force_split_point(words: Sequence[Word], w0: int, w1: int, max_words: int, max_seconds: float) -> int:
    """Index of the word after which an over-long piece splits."""
    count = w1 - w0 + 1
    edge = CLAUSE_MIN_WORDS if count >= 2 * CLAUSE_MIN_WORDS else 1
    candidates = range(w0 + edge - 1, w1 - edge + 1)
    if not candidates:
        candidates = range(w0, w1)
    widest = max(candidates, key=lambda position: (_gap(words, position), -position))
    if _gap(words, widest) >= FORCE_SPLIT_MIN_GAP:
        return widest
    early = w0 + max(1, (count * 3) // 4) - 1
    clause = [
        position
        for position in candidates
        if position <= early and CLAUSE_MARK_RE.search(words[position].text)
    ]
    if clause:
        return clause[-1]
    # Fill the first piece up to the limits, leaving the rest at least
    # ``edge`` words ("...its disruption" + "of sleep." would strand a scrap).
    position = w0
    while (
        position + 1 <= w1 - edge
        and position + 1 - w0 + 1 <= max_words
        and words[position + 1].end - words[w0].start <= max_seconds
    ):
        position += 1
    return position


def _force_split(words: Sequence[Word], piece: Piece, max_words: int, max_seconds: float) -> list[Piece]:
    pending = [piece]
    done: list[Piece] = []
    while pending:
        current = pending.pop()
        w0, w1, kind = current
        if w0 == w1 or not _too_long(words, current, max_words, max_seconds):
            done.append(current)
            continue
        split = _force_split_point(words, w0, w1, max_words, max_seconds)
        left_kind = "clause" if CLAUSE_MARK_RE.search(words[split].text) else "forced"
        pending.append((split + 1, w1, kind))
        pending.append((w0, split, left_kind))
    return done


def _is_fragment(words: Sequence[Word], piece: Piece, no_space: bool) -> bool:
    w0, w1, _ = piece
    if no_space:
        return sum(len(words[position].text) for position in range(w0, w1 + 1)) < FRAGMENT_MIN_CHARS_NO_SPACE
    return w1 - w0 + 1 <= FRAGMENT_MAX_WORDS


def _merge_fragments(
    words: Sequence[Word], pieces: list[Piece], no_space: bool, max_words: int, max_seconds: float
) -> list[Piece]:
    merged: list[Piece] = []
    position = 0
    while position < len(pieces):
        current = pieces[position]
        while position + 1 < len(pieces):
            w0, w1, kind = current
            following = pieces[position + 1]
            candidate = (w0, following[1], following[2])
            if (
                kind == "sentence"
                or not _is_fragment(words, current, no_space)
                or _speaker(words, current) != _speaker(words, following)
                or _gap(words, w1) >= FRAGMENT_MERGE_MAX_GAP
                or _too_long(words, candidate, max_words, max_seconds)
            ):
                break
            current = candidate
            position += 1
        merged.append(current)
        position += 1
    return merged
