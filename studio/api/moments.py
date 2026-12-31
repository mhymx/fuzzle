"""Bridge Fuzzle's second-based transcripts to SupoClip's clipping rules."""
import re
import statistics
from bisect import bisect_left, bisect_right
from supo import units, language, opening, spoken_passages, selection


def sentences(segments, lang, length):
    words = [units.Word(w["word"].strip(), w["start"], w["end"], w.get("speaker", s.get("speaker")))
             for s in segments for w in s["words"] if w["word"].strip()]
    if not words:
        return []
    no_space = language.is_no_space(lang, " ".join(w.text for w in words[:120]))
    limit = min(units.SENTENCE_MAX_SECONDS, length)
    pieces = [part for piece in units._sentence_pieces(words, lang)
              for part in units._force_split(words, piece, units.SENTENCE_MAX_WORDS, limit)]
    pieces = units._merge_fragments(words, pieces, no_space, units.SENTENCE_MAX_WORDS, limit)
    return [words[i:j+1] for i, j, _ in pieces]


def windows(segments, duration, length, lang, points):
    phrases = sentences(segments, lang, length)
    if not phrases:
        if len(points) > 2:
            from supo.action import action_window
            step = max(.1, points[1]["at"] - points[0]["at"])
            busy = action_window([pt["delta"] for pt in points], step, length)
            if busy:
                a = max(0, min(duration-length, busy[0]+points[0]["at"]))
                yield a, min(a+length, duration), ""
        for i in range(0, max(1, int(duration+.99)), max(3, int(length/2))):
            if i == 0 or duration-i >= min(5, length):
                yield i, min(i+length, duration), ""
        return
    for i, phrase in enumerate(phrases):
        start = max(0, phrase[0].start-.18)
        if i:
            start = min(phrase[0].start, max(start, phrases[i-1][-1].end))
        text = []
        for j in range(i, min(i+60, len(phrases))):
            end = min(duration, phrases[j][-1].end+.24)
            if j+1 < len(phrases):
                end = max(phrases[j][-1].end, min(end, phrases[j+1][0].start))
            text.extend(w.text for w in phrases[j])
            if end-start >= length*.62 or j == len(phrases)-1:
                if end-start >= min(6, length*.45, duration*.6) or (not i and j == len(phrases)-1):
                    yield start, end, " ".join(text)
                if end-start >= length:
                    break


def assess(text, lang, fit, speech, power, level, deltas):
    # The four SupoClip axes, estimated offline. These are editorial signals,
    # not a calibrated probability or a simulated language model response.
    first = text[:105]
    standalone = bool(text) and opening._stands_alone(first, lang)
    intrigue = bool(re.search(r"\b(why|how|what|wait|instead|secret|trick|bakit|paano|never|first|finally|imagine|nobody)\b|[?!]|\d", first, re.I))
    resolves = bool(re.search(r"\b(because|finally|until|turns out|actually|realized|instead|result|so that|kaya|pala)\b", text, re.I))
    payoff = bool(re.search(r'[.!。！…]["”]?$' , text)) and not language.forward_hook(text[-90:], lang)
    vivid = bool(re.search(r"\b(wow|love|hate|impossible|crazy|funniest|amazing|best|worst|grabe|never)\b|!",text,re.I))
    detail = bool(re.search(r"\d|\b(try|learn|example|tip|means|here.s|way to|steps?|how to|first)\b", text, re.I))
    tokens = re.findall(r"\w+", text.lower())
    variety = min(1, len(set(tokens))/max(8, len(tokens)*.58))
    peak = max(power, default=0)/level
    dynamic = (max(power, default=0)-min(power, default=0))/level
    motion = sum(min(1, x/22) for x in deltas)/max(1,len(deltas))
    action = .5*motion + .5*min(1,max(deltas,default=0)/40)
    if text:
        values = (4+10*standalone+7*intrigue+4*variety,
                  8*speech+5*peak+4*dynamic+5*action+3*vivid,
                  5*variety+5*payoff+5*resolves+4*detail+6*fit,
                  4*standalone+6*payoff+5*vivid+4*intrigue+3*fit+3*resolves)
        reason = ("A self-contained hook" if standalone and intrigue else
                  "Setup and payoff" if resolves and payoff else
                  "Sustained dialogue" if speech >= .78 else "Speech and scene timing")
    else:
        values = (min(25,max(deltas[:3],default=0)*.65), 14*motion+11*peak,
                  10*fit+10*action, 9*dynamic+12*action)
        reason = "Motion and audio only"
    axes = dict(zip(("hook","engagement","value","shareability"), [max(0,min(25,round(x))) for x in values]))
    return dict(score=sum(axes.values()), virality=axes, reason=reason, action=action)


def pool(analysis, duration, length, arcs=None):
    points, powers, segments = analysis["points"], analysis["energy"], analysis["segments"]
    lang = language.normalize_language_code(analysis.get("language")) or "en"
    level = max(.001, max(powers,default=0))
    times = [p["at"] for p in points]
    words = [dict(start=1000*w["start"],end=1000*w["end"]) for s in segments for w in s["words"]]
    speech = spoken_passages.build_speech_map([],words)
    starts = [w.start for w in speech.spans] if speech else []
    ranges = ([(c["start"],c["end"],c["quote"]) for c in arcs] if arcs is not None
              else windows(segments,duration,length,lang,points))
    out = []
    seen = set()
    for a,b,text in ranges:
        if b<=a or (a,b) in seen:
            continue
        seen.add((a,b))
        view = points[bisect_left(times,a):bisect_left(times,b)]
        faces = [pt["faces"][0] for pt in view if pt.get("faces")]
        share = 0
        if speech:
            spans = speech.spans[max(0,bisect_right(starts,a)-1):bisect_left(starts,b)]
            share = spoken_passages.SpeechMap(spans,speech.min_silence).speech_share(a,b)
        fit = 1-min(1,abs(b-a-length)/length)
        metrics = assess(text,lang,fit,share,powers[int(a*4):int(b*4)],level,[p["delta"] for p in view])
        out.append(dict(start=round(a,3),end=round(b,3),quote=text,**metrics,
                        hook=" ".join(text.split()[:7]).rstrip(",.") or "Untitled moment",
                        focus=round(statistics.median(faces)*100) if faces else 50))
    return out


def shortlist(ranked):
    """Give provider review distinct choices while retaining alternatives for a batch."""
    kept, other, bounds = [], [], []
    for c in ranked:
        span = (c["start"],c["end"])
        if len(kept)>=24 or any(selection._overlap_ratio(span,x)>selection.CANDIDATE_DEDUPE_OVERLAP_RATIO for x in bounds) or selection._covered_ratio(span,bounds)>selection.CANDIDATE_DEDUPE_COVERED_RATIO:
            other.append(c)
        else:
            kept.append(c)
            bounds.append(span)
    return kept+other


def spread_batch(ranked, count, duration):
    """Select distinct ranges before opening the editor.

    Keep the provider's first choice. Prefer the best pick per time band,
    then use weighted interval scheduling if those picks would crowd out
    a larger batch. The fallback order still allows transcript deduplication.
    """
    if len(ranked)<2 or count<=1 or duration<=0:
        return ranked
    first = ranked[0]
    rows = sorted(((r["end"],r["start"],i) for i,r in enumerate(ranked[1:],1)
                   if r["start"]>=first["end"] or r["end"]<=first["start"]))
    ends = [x[0] for x in rows]
    bands = set()
    quality = {}
    for i,r in enumerate(ranked):
        band = min(count-1,int(count*(r["start"]+r["end"])/(2*duration)))
        quality[i] = 1/(1+i*.1)+(1 if band not in bands else 0)
        bands.add(band)
    # One extra clip always outweighs a marginal improvement to a single clip.
    prev = [(0,())]*(len(rows)+1)
    links = [bisect_right(ends,a,0,j) for j,(_,a,_) in enumerate(rows)]
    for _ in range(min(count-1,len(rows))):
        cur = [(0,())]
        for j,(_,_,i) in enumerate(rows):
            value, picks = prev[links[j]]
            value += 2*count+quality[i]
            cur.append((value,picks+(i,)) if value>cur[-1][0] else cur[-1])
        if cur[-1][0]==prev[-1][0]:
            break
        prev = cur
    chosen = {0,*prev[-1][1]}
    return [ranked[i] for i in sorted(chosen)]+[c for i,c in enumerate(ranked) if i not in chosen]
