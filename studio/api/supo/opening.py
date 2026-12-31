# SupoClip 49af82b7, desktop extraction. See LICENSE and studio/UPSTREAM.md.
from __future__ import annotations

import math
import os
import re
import threading
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
_WORD_CHARS = re.compile(r"[\W_]+", re.UNICODE)

# The labelled second holds the intended first word; a sentence opening within this much after the label wins.
LABEL_SECONDS = 1.0
# A label inside a sentence goes back to its beginning when that is this close, else on to the next sentence.
START_BACK_SECONDS = 6.0
START_FORWARD_SECONDS = 4.0
# How far the opening may move back in all (to a sentence start, then for context).
START_REWIND_LIMIT_SECONDS = 12.0
# Context is the line just before, by the same voice: at most this long, after at most this much silence.
CONTEXT_MAX_SECONDS = 9.0
CONTEXT_MAX_GAP_SECONDS = 1.0
CONTEXT_MAX_STEPS = 2
# A bare agreement or a scrap this short at the opening is skipped rather than explained.
SKIP_MAX_SECONDS = 3.0
# A sentence the end label falls into is finished when that takes at most this long, else it is left out.
END_EXTEND_SECONDS = 7.0
# A question at the end takes its answer in when the answer starts this soon and is this short.
ANSWER_MAX_GAP_SECONDS = 1.2
ANSWER_MAX_SECONDS = 7.0
# A cut after a unit at least this strong is one a viewer does not notice (``workflows.boundaries``).
STRONG_END = 0.75
# Silence this long between a label and the nearest sentence means the pick's edge is action, not speech.
SILENT_EDGE_SECONDS = 1.5
# A speaker change inside a written sentence with less silence than this is a label a word off, not a new sentence.
MISLABELLED_GAP_SECONDS = 0.3
# A pause shorter than this before a lower-case word is a breath inside a sentence (as ``workflows.units``).
CONTINUATION_PAUSE_SECONDS = 2.5
# With no sentence start near the label (speech without punctuation), a silence at least this long is the opening.
OPENING_PAUSE_SECONDS = 0.4
# A reply this short after a question (within REPLY_MAX_GAP_SECONDS) needs the question.
REPLY_MAX_WORDS = 6
REPLY_MAX_GAP_SECONDS = 2.0
# Speech that runs straight from one sentence into the next leaves no silence to cut in: with less than this
# between two words, the cut goes to the quietest instant around the word boundary the transcript gives
# (its timings are good to a few hundredths of a second, which is the length of a consonant).
TIGHT_GAP_SECONDS = 0.2
QUIET_SEARCH_AFTER = 0.05
# At the opening the search barely enters the first word: a softly spoken first syllable is the quietest
# thing around, and a cut there takes it off (a "Pero" became "ro").
QUIET_SEARCH_INTO_WORD = 0.03
QUIET_WINDOW_SECONDS = 0.02
QUIET_HOP_SECONDS = 0.005
QUIET_SAMPLE_RATE = 16000
# The padding kept before the first word and after the last is silence by the transcript's times only. A
# transcript drops repeated words and times a word spoken over another voice late, so that padding can hold
# speech: sound that rises this much above the dip after the last word (before the first), near the level of
# the speech around it, for this long. The cut then goes to the dip. A word's own last consonant is shorter
# and quieter than that.
UNTIMED_RISE_DB = 10.0
UNTIMED_NEAR_SPEECH_DB = 12.0
UNTIMED_SUSTAIN_SECONDS = 0.15
UNTIMED_SUSTAIN_SHARE = 0.7
UNTIMED_SPEECH_SECONDS = 1.5      # the speech level is measured over this much of the clip at that edge
UNTIMED_LOOK_PAST_SECONDS = 0.2   # read this far past the cut, to tell a sustained sound from a click
# A sentence the speaker starts, drops and starts again ("As for the... As for the oven, we have...") is a
# false start: the next sentence opens with the same words, at least this many.
RESTART_MIN_WORDS = 2
# Edge review (``ai.review_clip_edges``): sentences shown beyond the clip's edge and inside it, how far an
# edge may move, and how closely stored edges must still match the transcript.
EDGE_CONTEXT_UNITS = 6
EDGE_INSIDE_UNITS = 4
EDGE_MAX_SHIFT_SECONDS = 20.0
REVIEWED_EDGE_TOLERANCE = 0.3
# Word times in a stitched file are whole milliseconds on its own timeline: a word at the very start or end of
# a stretch can read this far outside it.
WINDOW_EDGE_SECONDS = 0.002
# Speech still running where a section of a stitched file ends, or already running where it begins, was cut
# by the download and not by the speaker: its last word ends this close to the section's end without a full
# stop, its first word starts this close to the section's beginning in lower case.
SECTION_CUT_SECONDS = 2.5
# What the rules may shorten a pick to, as a share of what was picked.
MIN_KEPT_SHARE = 0.6

# First words that join a sentence to the one before it. Matched on the first token only (accents kept:
# Italian "e" is "and", "è" is "is").
_CONNECTIVES: Dict[str, frozenset] = {
    "en": frozenset({"and", "but", "so", "because", "or", "then", "also", "plus", "which", "although", "though",
                     "anyway", "anyways", "meanwhile", "otherwise", "instead", "therefore", "hence", "cause", "cuz"}),
    "es": frozenset({"y", "e", "pero", "porque", "pues", "entonces", "además", "aunque", "sino", "ni", "luego",
                     "así", "tampoco", "también"}),
    "pt": frozenset({"e", "mas", "porque", "pois", "então", "ou", "aí", "também", "porém", "portanto", "daí"}),
    "it": frozenset({"e", "ed", "ma", "perché", "quindi", "allora", "oppure", "però", "anche", "poi", "cioè",
                     "dunque", "infatti", "inoltre"}),
    "de": frozenset({"und", "aber", "also", "denn", "weil", "oder", "dann", "sondern", "außerdem", "deshalb",
                     "deswegen", "doch", "trotzdem", "danach"}),
    "fr": frozenset({"et", "mais", "donc", "car", "parce", "ou", "puis", "alors", "aussi", "ensuite", "pourtant"}),
    "pl": frozenset({"i", "a", "ale", "bo", "więc", "lub", "albo", "czyli", "potem", "oraz", "jednak", "ponieważ",
                     "dlatego", "też"}),
    "nl": frozenset({"en", "maar", "dus", "want", "of", "omdat", "toen", "ook", "daarna"}),
    "tr": frozenset({"ve", "ama", "fakat", "çünkü", "yani", "sonra", "ayrıca"}),
    "ru": frozenset({"и", "а", "но", "потому", "или", "потом", "также", "поэтому", "значит", "зато"}),
    # Romanian is often transcribed without its diacritics ("si" for "și").
    "ro": frozenset({"și", "şi", "si", "dar", "iar", "însă", "insa", "deci", "sau", "ori", "fiindcă", "fiindca",
                     "deoarece", "căci", "caci", "apoi", "așadar", "asadar", "totuși", "totusi", "atunci"}),
    "id": frozenset({"dan", "tapi", "tetapi", "namun", "karena", "jadi", "atau", "lalu", "kemudian", "terus",
                     "sehingga", "maka", "padahal", "soalnya"}),
}
# Words a line consists of when it only agrees or reacts.
_AGREEMENTS: Dict[str, frozenset] = {
    "en": frozenset({"yeah", "yes", "yep", "yup", "right", "okay", "ok", "exactly", "totally", "absolutely", "sure",
                     "true", "indeed", "mhm", "mm", "hmm", "oh", "ah", "wow", "nice", "cool", "no", "nah", "well",
                     "alright", "all", "definitely", "correct", "great", "good", "thanks", "thank", "you"}),
    "es": frozenset({"sí", "si", "claro", "vale", "exacto", "exactamente", "bueno", "ya", "no", "ok", "okay",
                     "total", "eso", "ajá", "pues", "gracias"}),
    "pt": frozenset({"sim", "claro", "exato", "exatamente", "pois", "é", "tá", "ok", "não", "isso", "obrigado"}),
    "it": frozenset({"sì", "si", "esatto", "esattamente", "certo", "ok", "okay", "va", "bene", "no", "già",
                     "ecco", "grazie"}),
    "de": frozenset({"ja", "genau", "okay", "ok", "richtig", "stimmt", "nein", "gut", "klar", "danke", "ne"}),
    "fr": frozenset({"oui", "ouais", "voilà", "exactement", "d'accord", "non", "bon", "ok", "okay", "merci"}),
    "pl": frozenset({"tak", "no", "dokładnie", "właśnie", "nie", "dobra", "okej", "ok", "jasne", "dzięki"}),
    "nl": frozenset({"ja", "precies", "oké", "ok", "nee", "klopt", "goed", "juist"}),
    "ro": frozenset({"da", "exact", "sigur", "desigur", "bine", "corect", "ok", "okay", "nu", "mersi"}),
    "id": frozenset({"ya", "iya", "betul", "benar", "oke", "ok", "okay", "tidak", "nggak", "enggak", "sip"}),
}
# English openers that need the line before them (ported from the first highlights snap). "I", "we" and
# "this" are left out on purpose: they often start a real claim.
_WEAK_OPENERS_EN = frozenset({"like", "dude", "yeah", "yes", "yep", "yup", "well", "right", "okay", "ok", "exactly",
                              "totally", "absolutely", "he", "she", "they", "them", "him", "her",
                              "he's", "she's", "they're", "they've", "he'd", "she'd", "they'd"})
_BACK_REFERENCES_EN = ("we mentioned", "i mentioned", "you mentioned", "as i said", "like i said", "i said",
                       "we said", "before we started", "that point", "that sentiment", "he made", "she made",
                       "they made", "that's why", "which is why", "this is why")
_HESITATIONS = frozenset({"um", "umm", "uh", "uhh", "uhm", "erm", "hmm", "äh", "ähm", "öh", "eh", "euh", "ehm", "mm"})


def _opening_tokens(text: str) -> list:
    """Lower-case words of a unit, punctuation removed (inner apostrophes kept), leading hesitations dropped."""
    lowered = unicodedata.normalize("NFC", text or "").casefold().replace("’", "'").replace("‘", "'")
    spaced = "".join(" " if unicodedata.category(char)[0] in "PS" and char != "'" else char for char in lowered)
    tokens = [token.strip("'") for token in spaced.split()]
    tokens = [token for token in tokens if token]
    while tokens and tokens[0] in _HESITATIONS:
        tokens.pop(0)
    return tokens


def is_agreement(text: str, language: Optional[str]) -> bool:
    """A line that only agrees or reacts ("Yeah, exactly.", "Sí, claro.", "Ja, genau.")."""
    words = _AGREEMENTS.get(language or "")
    tokens = _opening_tokens(text)
    return bool(words) and bool(tokens) and len(tokens) <= 4 and all(token in words for token in tokens)


# Two-word openers that restate the line before ("that is", "in other words").
_RESTATEMENTS: Dict[str, frozenset] = {
    "en": frozenset({"in other", "that is", "meaning that"}),
    "es": frozenset({"es decir", "o sea"}),
    "pt": frozenset({"ou seja", "quer dizer"}),
    "de": frozenset({"das heißt", "sprich also"}),
    "fr": frozenset({"c'est-à-dire", "autrement dit"}),
    "it": frozenset({"vale a", "in altre"}),
}


def leans_back(text: str, language: Optional[str]) -> bool:
    """Whether a sentence opens on something only the line before explains (a conjunction, "he", "as I said")."""
    tokens = _opening_tokens(text)
    if not tokens:
        return False
    if tokens[0] in _CONNECTIVES.get(language or "", ()):
        return True
    if " ".join(tokens[:2]) in _RESTATEMENTS.get(language or "", ()):
        return True
    if language == "en":
        if tokens[0] in _WEAK_OPENERS_EN:
            return True
        phrase = " ".join(tokens[:12])
        return any(reference in phrase for reference in _BACK_REFERENCES_EN)
    return False


def _stands_alone(text: str, language: Optional[str]) -> bool:
    """Whether a line can open a clip: it neither leans on, agrees with, nor wraps up what came before."""
    from .language import opens_with_back_reference, resolution_closer

    return not (
        leans_back(text, language)
        or is_agreement(text, language)
        or opens_with_back_reference(text, language)
        or resolution_closer(text, language)
    )
