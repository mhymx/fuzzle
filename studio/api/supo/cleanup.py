"""SupoClip media/timeline.py cleanup with Fuzzle cached activity and word timings."""
import re
from typing import Optional, List, Any, Dict, Tuple
from .clip_cleanup import DEFAULT_PAUSE_THRESHOLD_MS, default_filtered_words, clip_cleanup_enabled

PAUSE_RETAINED_SILENCE_SECONDS = 0.4
CROSSFADE_MAX_SECONDS = 0.15
PAUSE_EDGE_PADDING_SECONDS = (PAUSE_RETAINED_SILENCE_SECONDS + CROSSFADE_MAX_SECONDS) / 2
PAUSE_LEAD_IN_SECONDS = 0.1
PAUSE_TAIL_SECONDS = 0.25

def active_gap_ranges(data, gaps, spoken, **kwargs):
    # Preserve sustained motion and significant sound during a pause.
    return [[(max(a,x),min(b,y)) for x,y in data["activity"] if x<b and y>a] for a,b in gaps]

def _normalize_cleanup_token(value: str) -> str:
    return re.sub(r"[^a-z0-9']+", "", value.lower())


def _build_cleanup_phrases(
    remove_filler_words: bool,
    filtered_words: Optional[List[str]],
    language_code: Optional[str] = "en",
) -> List[List[str]]:
    raw_phrases: List[str] = []
    if remove_filler_words:
        raw_phrases.extend(default_filtered_words(language_code))
    raw_phrases.extend(filtered_words or [])

    normalized_phrases: List[List[str]] = []
    seen: set[tuple[str, ...]] = set()
    for phrase in raw_phrases:
        tokens = [
            _normalize_cleanup_token(part)
            for part in phrase.split()
            if _normalize_cleanup_token(part)
        ]
        if not tokens:
            continue
        key = tuple(tokens)
        if key in seen:
            continue
        seen.add(key)
        normalized_phrases.append(tokens)

    normalized_phrases.sort(key=len, reverse=True)
    return normalized_phrases


def _merge_intervals(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    if not intervals:
        return []

    merged: List[Tuple[float, float]] = []
    for start, end in sorted(intervals):
        if end <= start:
            continue
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
            continue
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return merged


EDGE_GAP_MIN_CHECK_SECONDS = 0.6     # a shorter silence at a clip's edge is cut without looking for action
FILLER_ACTION_MARGIN_SECONDS = 0.25  # action this close to a removed filler is the filler itself


def _subtract_intervals(
    intervals: List[Tuple[float, float]], holes: List[Tuple[float, float]]
) -> List[Tuple[float, float]]:
    """``intervals`` without the parts covered by ``holes``, in order."""
    result = list(intervals)
    for hole_start, hole_end in holes:
        result = [
            piece
            for start, end in result
            for piece in ((start, min(end, hole_start)), (max(start, hole_end), end))
            if piece[1] > piece[0]
        ]
    return result


def build_clip_keep_ranges(
    video_path: dict,
    clip_start: float,
    clip_end: float,
    cleanup_settings: Optional[Dict[str, Any]] = None,
) -> List[Tuple[float, float]]:
    """Build source-video keep ranges after removing pauses and filtered words."""
    if clip_end <= clip_start:
        return []

    settings = cleanup_settings or {}
    if not clip_cleanup_enabled(settings):
        return [(clip_start, clip_end)]

    transcript_data = video_path
    if not transcript_data or not transcript_data.get("words"):
        return [(clip_start, clip_end)]

    relevant_words = [w for w in transcript_data["words"] if clip_start <= w["start"] < clip_end]
    if not relevant_words:
        return [(clip_start, clip_end)]

    removal_intervals: List[Tuple[float, float]] = []
    pause_threshold_seconds = max(
        0.25, float(settings.get("pause_threshold_ms", DEFAULT_PAUSE_THRESHOLD_MS)) / 1000.0
    )
    cut_long_pauses = bool(settings.get("cut_long_pauses"))
    # The silence kept on each side of a cut (edit_fx.pacing keeps less of it).
    edge = float(settings.get("pause_edge_seconds") or PAUSE_EDGE_PADDING_SECONDS)

    filler_indices: set[int] = set()
    phrase_tokens = _build_cleanup_phrases(
        bool(settings.get("remove_filler_words")),
        settings.get("filtered_words"),
        transcript_data.get("language_code"),
    )
    if phrase_tokens:
        normalized_words = [
            _normalize_cleanup_token(word["text"]) for word in relevant_words
        ]
        idx = 0
        while idx < len(relevant_words):
            matched_length = 0
            for phrase in phrase_tokens:
                end_idx = idx + len(phrase)
                if end_idx > len(normalized_words):
                    continue
                if normalized_words[idx:end_idx] == phrase:
                    matched_length = len(phrase)
                    break

            if matched_length:
                removal_intervals.append(
                    (
                        relevant_words[idx]["start"],
                        relevant_words[idx + matched_length - 1]["end"],
                    )
                )
                filler_indices.update(range(idx, idx + matched_length))
                idx += matched_length
                continue

            idx += 1

    # Removed fillers count as silence, so "point. um... next" compresses as one
    # pause rather than leaving dead air on both sides of the cut filler.
    spoken_words = [
        word for index, word in enumerate(relevant_words) if index not in filler_indices
    ]
    if not spoken_words:
        # Nothing but filtered words: cutting them would leave only dead air.
        return [(clip_start, clip_end)]
    if cut_long_pauses:
        # Compress long pauses instead of cutting them out entirely: keep a
        # short breath of silence on each side so the edit doesn't sound
        # clipped and the junction crossfade only blends silence.
        def compress_pause(
            silence_start: float, silence_end: float, keep_before: float, keep_after: float
        ) -> None:
            removal_start = silence_start + keep_before
            removal_end = silence_end - keep_after
            if removal_end - removal_start >= 0.05:
                removal_intervals.append((removal_start, removal_end))

        # Every silence is checked for action before it is cut: the ones between words, and the ones before
        # the first word and after the last. Gameplay or music with a single stray word is a clip of the
        # action, not of that word. Each gap carries the silence kept at its two ends: none at the clip's own
        # edge, a breath next to a word.
        gaps: List[Tuple[float, float, float, float]] = []
        if spoken_words[0]["start"] - clip_start >= pause_threshold_seconds:
            gaps.append((clip_start, spoken_words[0]["start"], 0.0, PAUSE_LEAD_IN_SECONDS))
        gaps.extend(
            (current["end"], nxt["start"], edge, edge)
            for current, nxt in zip(spoken_words, spoken_words[1:])
            if nxt["start"] - current["end"] >= pause_threshold_seconds
        )
        if clip_end - spoken_words[-1]["end"] >= pause_threshold_seconds:
            gaps.append((spoken_words[-1]["end"], clip_end, PAUSE_TAIL_SECONDS, 0.0))
        # An edge gap too short to judge (two frames are needed) is cut as it always was.
        checked = [
            index for index, (gap_start, gap_end, keep_first, keep_last) in enumerate(gaps)
            if (keep_first and keep_last) or gap_end - gap_start >= EDGE_GAP_MIN_CHECK_SECONDS
        ]
        found = active_gap_ranges(
            video_path,
            [gaps[index][:2] for index in checked],
            [(word["start"], word["end"]) for word in spoken_words],
            **({"sustained": True} if settings.get("pause_edge_seconds") else {}),
        ) if checked else []
        protected: List[List[Tuple[float, float]]] = [[] for _ in gaps]
        # A filler that is being removed is loud, so it reads as action and would protect the silence around
        # it: "Um ... so" would open on dead air. Its span is taken out of the action again.
        fillers = [(start - FILLER_ACTION_MARGIN_SECONDS, end + FILLER_ACTION_MARGIN_SECONDS)
                   for start, end in removal_intervals]
        for index, action in zip(checked, found):
            protected[index] = [
                window for window in _subtract_intervals(action, fillers)
                if window[1] - window[0] >= FILLER_ACTION_MARGIN_SECONDS
            ]
        for (gap_start, gap_end, keep_first, keep_last), action in zip(gaps, protected):
            cursor, at_start = gap_start, True
            # Keep detected action, compressing only the quiet windows between it.
            for action_start, action_end in action:
                if action_start - cursor >= pause_threshold_seconds:
                    compress_pause(
                        cursor, action_start,
                        keep_first if at_start else edge, edge,
                    )
                if action_end > cursor:
                    cursor, at_start = action_end, False
            if gap_end - cursor >= pause_threshold_seconds:
                compress_pause(cursor, gap_end, keep_first if at_start else edge, keep_last)

    merged_removals = _merge_intervals(removal_intervals)
    if not merged_removals:
        return [(clip_start, clip_end)]

    def worth_keeping(start: float, end: float) -> bool:
        # Slivers between two cuts are dropped, unless a spoken word sits in
        # one: a quick word between fillers is still part of the sentence.
        if end - start >= 0.12:
            return True
        return end > start and any(
            start <= (word["start"] + word["end"]) / 2 <= end for word in spoken_words
        )

    keep_ranges: List[Tuple[float, float]] = []
    cursor = clip_start
    for removal_start, removal_end in merged_removals:
        if worth_keeping(cursor, removal_start):
            keep_ranges.append((cursor, removal_start))
        cursor = max(cursor, removal_end)

    if worth_keeping(cursor, clip_end):
        keep_ranges.append((cursor, clip_end))

    total_kept = sum(max(0.0, end - start) for start, end in keep_ranges)
    if not keep_ranges or total_kept < 0.5:
        return [(clip_start, clip_end)]

    return keep_ranges
