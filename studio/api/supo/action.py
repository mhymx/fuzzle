# SupoClip 49af82b7, desktop extraction. See LICENSE and studio/UPSTREAM.md.
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Timer
from typing import Any, Dict, List, Optional, Sequence, Tuple
import logging
import subprocess
import time

import numpy as np

logger = logging.getLogger(__name__)

Span = Tuple[float, float]

FRAME_SIZE = (160, 90)
FRAME_FPS = 4.0

# Mean change between two frames a quarter of a second apart, in grey levels. Measured on a gameplay
# recording at this size: play 12-40 (0.97-0.99 of its frames at 10 or more), menus and loading screens
# 0.3-0.5 (0.04-0.15), a reel of studio logos 2 (0.28), a talking head under 5.
ACTION_MOTION_LEVEL = 10.0
ACTION_SHARE = 0.5              # of the frames around a moment that move, for the moment to count as action
ACTION_SHARE_SECONDS = 6.0      # ... "around" is this wide
ACTION_GAP_SECONDS = 4.0        # a pause in the action shorter than this does not end it
ACTION_MIN_SECONDS = 12.0       # shorter, a moving stretch is a transition or an animated logo
ACTION_SCORE_CAP = 60.0         # a cut changes the whole frame at once; it is not three times the action
ACTION_TIE = 0.03               # an opening this close to the busiest window is as good, and is used
# A window this close to where the action ends is moved to end with it: the finish, the crash or the goal
# is what the seconds before it lead up to. Likewise at the start, so the clip opens as the action does.
ACTION_EDGE_SECONDS = 5.0

# Speech that fills this much of a stretch makes it a talk: its fallback keeps its start.
SPEECH_SHARE_MAX = 0.2

# The whole-source pass.
PROBE_SECONDS = 0.8             # one burst: four frames, three differences
PROBE_SPACING_SECONDS = 4.0
PROBE_MAX = 150                 # a long video is probed further apart, not longer
PROBE_WORKERS = 3
PROBE_BUDGET_SECONDS = 90.0
SPAN_EDGE_SECONDS = 3.0         # fetched past the action's ends, which the probes place only roughly

# Sound alone. A sudden sound is a 50 ms window this much louder than the second before it.
SOUND_RATE = 8000
SOUND_WINDOW_SECONDS = 0.05
SOUND_FLOOR_DB = -60.0
SOUND_BUDGET_SECONDS = 300.0
SOUND_ONSET_DB = 8.0
# Sudden sounds per second, measured: play about 2, menu music 0.3-0.8, a logo reel 1.
SOUND_EVENTS_MIN = 1.2          # the stretch has this many, and ...
SOUND_STANDOUT = 1.5            # ... this many times the opening's, or the opening is as good a guess


def motion_levels(frames: np.ndarray) -> np.ndarray:
    """Mean absolute change between consecutive grey frames (``len(frames) - 1`` values)."""
    if len(frames) < 2:
        return np.zeros(0, dtype=np.float32)
    return np.abs(np.diff(frames.astype(np.int16), axis=0)).mean(axis=(1, 2)).astype(np.float32)


def _rolling_mean(values: np.ndarray, width: int) -> np.ndarray:
    """Centred mean over ``width`` samples; the ends average what exists."""
    width = max(1, min(int(width), len(values)))
    sums = np.convolve(values, np.ones(width), mode="same")
    counts = np.convolve(np.ones(len(values)), np.ones(width), mode="same")
    return sums / counts


def action_stretches(levels: Sequence[float], step: float) -> List[Span]:
    """Stretches of sustained motion, in seconds from the first sample; ``step`` is the seconds per sample.

    A moment is action when most of the frames around it move. Single moving frames (a cut, a menu page
    turning) are not, and a still beat inside the action (a held frame, a flash to white) does not split it.
    Each stretch starts and ends on a frame of the action: the frame a cut leads to or from is left out.
    """
    values = np.asarray(levels, dtype=np.float32)
    if not len(values) or step <= 0:
        return []
    moving = values >= ACTION_MOTION_LEVEL
    share = _rolling_mean(moving.astype(np.float32), int(round(ACTION_SHARE_SECONDS / step)))
    inside = share >= ACTION_SHARE
    runs: List[List[int]] = []
    start = None
    for index, flag in enumerate(list(inside) + [False]):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            if runs and (start - runs[-1][1]) * step <= ACTION_GAP_SECONDS:
                runs[-1][1] = index
            else:
                runs.append([start, index])
            start = None
    stretches: List[Span] = []
    for first, last in runs:
        active = np.flatnonzero(moving[first:last])
        if not len(active):
            continue
        first, last = first + int(active[0]), first + int(active[-1]) + 1
        # ``values[i]`` is the change from frame i to i + 1. Next to stillness, that change may be the cut
        # itself: the still frame on its far side is not part of the action.
        if first > 0:
            first += 1
        if last < len(values):
            last -= 1
        if (last - first) * step >= ACTION_MIN_SECONDS:
            stretches.append((first * step, last * step))
    return stretches


def action_share(levels: Sequence[float], step: float, start: float, end: float) -> float:
    """Share of ``start``-``end`` (seconds from the first sample) that is inside sustained action."""
    if end <= start:
        return 0.0
    covered = sum(
        max(0.0, min(end, stretch_end) - max(start, stretch_start))
        for stretch_start, stretch_end in action_stretches(levels, step)
    )
    return covered / (end - start)


def _busiest(levels: Sequence[float], step: float, target_seconds: float) -> Optional[Tuple[Span, Span]]:
    """(window, the stretch it is in) for the busiest ``target_seconds`` of sustained action, or None."""
    values = np.asarray(levels, dtype=np.float32)
    stretches = action_stretches(values, step)
    if not stretches:
        return None
    longest = max(stretches, key=lambda item: item[1] - item[0])
    if longest[1] - longest[0] < target_seconds:
        # No stretch holds a whole clip. Half a clip of action beats a whole one that is half menu.
        if longest[1] - longest[0] >= max(ACTION_MIN_SECONDS, target_seconds / 2.0):
            return longest, longest
        return None
    width = max(1, int(round(target_seconds / step)))
    second = max(1, int(round(1.0 / step)))
    # Over a second, the middle value: one cut or flash is not a second of action.
    padded = np.pad(values, (second // 2, second - 1 - second // 2), mode="edge")
    steady = np.median(np.lib.stride_tricks.sliding_window_view(padded, second), axis=1)
    sums = np.concatenate([[0.0], np.cumsum(np.minimum(steady, ACTION_SCORE_CAP), dtype=np.float64)])
    best: Optional[Tuple[float, int, Span]] = None
    candidates: List[Tuple[float, int, Span]] = []
    for stretch in stretches:
        first, last = int(round(stretch[0] / step)), int(round(stretch[1] / step))
        if last - first < width:
            continue
        scores = (sums[first + width:last + 1] - sums[first:last + 1 - width]) / width
        top = float(scores.max())
        # In footage that moves evenly every window ties, and the clip opens where the action does.
        index = 0 if scores[0] >= top * (1.0 - ACTION_TIE) else int(np.argmax(scores))
        candidates.append((top, first + index, stretch))
    for candidate in candidates:
        if best is None or candidate[0] > best[0] * (1.0 + ACTION_TIE):
            best = candidate
    if best is None:
        return None
    start, (stretch_start, stretch_end) = best[1] * step, best[2]
    length = width * step
    # Only an end that was seen counts: at the edge of what was looked at, the action may go on.
    if stretch_end < len(values) * step - step and stretch_end - (start + length) <= ACTION_EDGE_SECONDS:
        start = stretch_end - length
    elif stretch_start > 0 and start - stretch_start <= ACTION_EDGE_SECONDS:
        start = stretch_start
    return (start, start + length), best[2]


def action_window(levels: Sequence[float], step: float, target_seconds: float) -> Optional[Span]:
    """The busiest ``target_seconds`` of sustained action in ``levels`` (seconds from the first sample).

    None when nothing moves for long enough: a talking head, slides, a menu. The whole of the longest
    stretch when none is as long as the clip.
    """
    found = _busiest(levels, step, target_seconds)
    return found[0] if found else None
