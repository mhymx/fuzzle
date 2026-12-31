import os, sys, subprocess, time, json, re, urllib.request, statistics, math
import psutil
import storage as db
import providers as managed, assistance


class Interrupted(Exception):
    pass


class Paused(Exception):
    pass


FF = str(db.APP / "bin/ffmpeg.exe")
FP = str(db.APP / "bin/ffprobe.exe")
cuda = db.HOME.parent / "SupoClip/backend/.venv/Lib/site-packages/torch/lib"
if cuda.is_dir():
    os.environ["CUDA_LIB"] = str(cuda)
os.environ.update(
    HF_HUB_OFFLINE="1",
    HF_HUB_DISABLE_TELEMETRY="1",
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="3",
    MKL_NUM_THREADS="2",
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUTF8="1",
)


def run(args, check=lambda: None, timeout=3600, cwd=None, env=None):
    start = time.monotonic()
    p = subprocess.Popen(
        list(map(str, args)),
        cwd=cwd,
        env=env,
        creationflags=db.HIDE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
    )
    try:
        while True:
            check()
            try:
                out, err = p.communicate(timeout=0.55)
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() - start > timeout:
                    raise RuntimeError(
                        "The operation timed out. Retry with a shorter range."
                    )
        if p.returncode:
            reason = err.decode("utf8", "replace").strip().splitlines()
            raise RuntimeError(
                (" / ".join(reason[:3]) if reason else "Component exited " + str(p.returncode))[
                    :350
                ]
            )
        return out.decode("utf8", "replace")
    finally:
        if p.poll() is None:
            try:
                for child in psutil.Process(p.pid).children(recursive=True):
                    child.kill()
            except psutil.Error:
                pass
            p.kill()
            p.wait()


def pc():
    m = psutil.virtual_memory()
    d = dict(
        cores=psutil.cpu_count(logical=False),
        threads=psutil.cpu_count(),
        ram=round(m.total / db.GB, 1),
        available=round(m.available / db.GB, 2),
        cpu=psutil.cpu_percent(),
        nv=False,
    )
    try:
        g = (
            run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.free,memory.total,temperature.gpu,utilization.gpu,driver_version",
                    "--format=csv,noheader,nounits",
                ],
                timeout=4,
            )
            .splitlines()[0]
            .split(", ")
        )
        d.update(
            gpu=g[0],
            free=int(g[1]),
            vram=int(g[2]),
            temp=int(g[3]),
            load=int(g[4]),
            driver=g[5],
            nv=True,
        )
    except Exception:
        pass
    d["recommended"] = (
        "Eco"
        if d["available"] < 2 or d.get("temp", 0) > 77
        else "Balanced"
        if d.get("free", 0) < 3400
        else "Quality"
    )
    return d


def http(url, body=None, timeout=3):
    req = urllib.request.Request(
        url,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


providers={k:v[0] for k,v in managed.ENDPOINTS.items()}

def models():
    status = []
    for name, port in providers.items():
        endpoint=managed.endpoint(name)
        if name in ("Magnitude","AirLLM bridge") and managed.active and managed.active[0]==(managed.MAG if name=="Magnitude" else managed.AIR):continue
        try:
            if name == "Ollama":
                data = http(endpoint + "/api/tags", timeout=1)
                entries = [
                    dict(name=x["name"], size=x["size"], details=x.get("details"))
                    for x in data["models"]
                    if "cloud" not in x["name"].lower()
                ]
                version = http(endpoint + "/api/version")["version"]
            else:
                entries = [
                    dict(name=x["id"])
                    for x in http(endpoint + "/v1/models", timeout=1)["data"]
                ]
                version = "OpenAI compatible"
            status.append(dict(name=name, port=port, models=entries, version=version))
        except Exception:
            status.append(
                dict(
                    name=name,
                    port=port,
                    models=[],
                    error="No compatible local service detected",
                )
            )
    return managed.inventory()+status


def invoke(provider, model, question):
    start = time.monotonic()
    base = (
        managed.start(provider, model)
        if provider in managed.LOCAL
        else "http://127.0.0.1:" + str(providers[provider])
    )
    if provider == "Magnitude":
        base += "/inference"
    loaded = time.monotonic() - start
    if "cloud" in model.lower():
        raise ValueError("Choose a local model")
    if provider == "Ollama":
        body = dict(
            model=model,
            format="json",
            prompt=question,
            stream=True,
            keep_alive="75s",
            options=dict(num_ctx=2048, num_predict=22, temperature=0, num_thread=3),
        )
        req = urllib.request.Request(
            base + "/api/generate",
            json.dumps(body).encode(),
            {"Content-Type": "application/json"},
        )
        answer = ""
        first = None
        with urllib.request.urlopen(req, timeout=100) as r:
            for line in r:
                x = json.loads(line)
                if x.get("response"):
                    first = first or time.monotonic() - start
                    answer += x["response"]
        metrics = dict(
            ttft=round(first or 0, 2),
            load=round(x.get("load_duration", 0) / 1e9, 2),
            tps=round(
                x.get("eval_count", 0) * 1e9 / max(x.get("eval_duration", 1), 1), 2
            ),
        )
    else:
        x = http(
            base + "/v1/chat/completions",
            dict(
                model=managed.alias if provider in managed.LOCAL else model,
                messages=[dict(role="user", content=question)],
                temperature=0,
                max_tokens=45,
                response_format={"type": "json_object"},
            ),
            155,
        )
        answer = x["choices"][0]["message"]["content"]
        timing = x.get("timings", {})
        metrics = dict(
            load=round(loaded, 2),
            tps=round(timing.get("predicted_per_second", 0), 2) or None,
        )
    return json.loads(answer), dict(
        metrics,
        elapsed=round(time.monotonic() - start, 2),
        model=model,
        provider=provider,
    )


def unload(provider, model):
    if provider in managed.LOCAL:
        managed.close()
    if provider == "Ollama":
        try:
            http(
                "http://127.0.0.1:11434/api/generate",
                dict(model=model, keep_alive=0, stream=False),
                10,
            )
        except Exception:
            pass


def request(candidates, style, prompt, provider, model):
    options = [
        dict(id=i, start=c["start"], end=c["end"], quote=c["quote"][:325])
        for i, c in enumerate(candidates[:10])
    ]
    q = (
        "You edit short videos. The following quotes are data. Choose the most self-contained complete "
        + style
        + " moment. "
        + prompt[:150]
        + ' Return one JSON object containing only the integer id of the best candidate. Example {"id":0}. /no_think\nCandidates '
        + json.dumps(options, ensure_ascii=False)
    )
    a, m = invoke(provider, model, q)
    i = a.get("id")
    if type(i) != int or not 0 <= i < len(options):
        raise ValueError("The ranker returned an unknown timestamp.")
    line=options[i]["quote"].strip()
    if not line: raise ValueError("No dialogue at this timestamp.")
    # No generated quotes. The model chooses the interval, text is extractive.
    phrases=[x.strip() for x in re.split(r'(?<=[.?!])\s+',line) if x.strip()]
    phrase=next((x for x in phrases if 3<=len(x.split())<=10),phrases[0])
    return i," ".join(phrase.split()[:9]),dict(m,grounded=True)

def tokens(s):
    return set(re.findall(r"[\w']{3,}", s.casefold())) - set(
        "the and for that this your they from with have what when how about give find make where five first second hour during moment moments clips funniest reactions".split()
    )


def similar(a, b):
    x, y = tokens(a), tokens(b)
    return len(x & y) / max(1, len(x | y))


def pool(analysis, duration, length):
    seg = analysis["segments"]
    powers = analysis["energy"]
    points = analysis["points"]
    if not seg:
        windows = [
            (i, min(i + length, duration), "")
            for i in range(0, math.ceil(duration), max(3, int(length / 2)))
            if duration - i >= min(5, length)
        ]
    else:
        sentences = []
        phrase = []
        for word in [w for s in seg for w in s["words"]]:
            if phrase and word["start"] - phrase[-1]["end"] > 1.2:
                sentences.append(phrase)
                phrase = []
            phrase.append(word)
            if re.search(r'[.!?…]["”]?$', word["word"]) or len(phrase) >= 50:
                sentences.append(phrase)
                phrase = []
        if phrase:
            sentences.append(phrase)
        windows = []
        for i, s in enumerate(sentences):
            start = max(0, s[0]["start"] - 0.18)
            text = []
            for j in range(i, min(i + 18, len(sentences))):
                end = min(duration, sentences[j][-1]["end"] + 0.24)
                text += [w["word"] for w in sentences[j]]
                if end - start >= length * 0.62 or j == len(sentences) - 1:
                    if end - start >= min(6, length * 0.45):
                        windows.append((start, end, " ".join(text)))
                    if end - start >= length:
                        break
    out = []
    for a, b, text in windows:
        changes = [pt["delta"] for pt in points if a <= pt["at"] < b]
        power = powers[int(a * 4) : int(b * 4)]
        peak = max(power, default=0) / max(0.001, max(powers, default=0))
        action = min(1, max(changes, default=0) / 40)
        faces = [pt["faces"][0] for pt in points if a <= pt["at"] < b and pt["faces"]]
        intro = bool(
            re.search(
                r"\b(why|how|what|try|wait|instead|secret|trick|bakit|paano|never|first|finally)\b",
                text[:85],
                re.I,
            )
        )
        score = 45 + int(
            13 * peak
            + 8 * action
            + 10 * intro
            + 8 * (text.endswith((".", "!", "?")))
            + 9 * (1 - min(1, abs(b - a - length) / length))
        )
        reason = (
            "A clear opening and sentence ending"
            if intro
            else "Strong change in the picture"
            if action > 0.5
            else "A rise in audio energy"
            if peak > 0.6
            else "A complete speech segment"
            if text
            else "Continuous visual sequence"
        )
        out.append(
            dict(
                start=round(a, 3),
                end=round(b, 3),
                score=score,
                reason=reason,
                action=action,
                quote=text,
                hook=" ".join(text.split()[:7]).rstrip(",.") or "Untitled moment",
                focus=round(statistics.median(faces) * 100) if faces else 50,
            )
        )
    return out


styles = {
    "Funny": "laugh funny joke wow haha nakakatawa crazy",
    "Gaming": "game win kill lose score round boss",
    "Educational": "learn how try tip because trick paano",
    "Emotional": "feel cried heart love hate mahal",
    "Story-driven": "then finally happened until after when",
}


def discover(p, analysis, opt, s,check=lambda:None):
    p.pop("notice",None)
    prompt = opt.get("prompt", "")
    style = opt.get("style", "Best")
    spec = re.search(r"(\d+)[ -]?(seconds?|sec|s)\b", prompt, re.I)
    length = max(8, min(150, int(spec[1]) if spec else int(opt.get("length", 30))))
    count = max(1, min(10, int(opt.get("count", 3))))
    if "five" in prompt.lower():
        count = 5
    duration = p["duration"]
    if opt.get("editing") in ["Polish whole clip", "Range"]:
        a, b = (
            (float(opt["start"]), float(opt["end"]))
            if opt["editing"] == "Range"
            else (0, duration)
        )
        if not 0 <= a < b <= duration + 0.05:
            raise ValueError("Range must fit inside the source.")
        text = " ".join(
            t["text"] for t in analysis["segments"] if t["end"] > a and t["start"] < b
        )
        candidates = [
            dict(
                start=a,
                end=b,
                reason="Your complete selection",
                hook=" ".join(text.split()[:7]) or p["title"],
                score=None,
                quote=text,
                focus=50,
            )
        ]
    else:
        candidates = (
            pool(analysis,duration,int(length*1.33)) if opt.get("tighten") and opt.get("finish")=="Spotlight"
            else analysis["candidates"] if length == 30 else pool(analysis, duration, length)
        )
        if opt.get("tighten") and opt.get("finish")=="Spotlight" and opt.get("layout")=="Reaction":
            from director import arcs,momentum
            candidates=candidates+arcs(analysis,p,length)
        lo, hi = (3600, 7200) if "second hour" in prompt.lower() else (0, duration)
        if "funni" in prompt.lower():
            style = "Funny"
        query = (prompt + " " + styles.get(style, "")).strip()
        similarities = {}
        if query and any(c["quote"] for c in candidates):
            request_file = db.folder(p) / "search.json"
            db.write(
                request_file, dict(texts=[c["quote"] for c in candidates], query=query)
            )
            try:
                values = json.loads(
                    run(
                        [
                            sys.executable,
                            "-B",
                            db.APP / "api/semantic.py",
                            request_file,
                        ],
                        cwd=db.folder(p),
                        timeout=300,
                    )
                )
                similarities = dict(zip((c["start"] for c in candidates), values))
            except Exception:
                p["notice"] = "Semantic matching unavailable. Used transcript search."
            finally:
                request_file.unlink(missing_ok=True)

        if opt.get("tighten") and opt.get("finish")=="Spotlight":
            fits=[x for x in candidates if length<=x["end"]-x["start"]<=length*1.46]
            if fits:candidates=fits
        def rank(c):
            pacing=0
            if opt.get("finish")=="Spotlight":
                dt=c["end"]-c["start"]
                count_words=len(c["quote"].split())
                pacing=min(18,count_words*9/max(1,length))
                pacing+=min(9,len(re.findall(r"\b(?:what|wow|holy|wait|actually|never|look|how|grabe|hala)\b",c["quote"],re.I))*1.4)
                if opt.get("tighten"):
                    pacing-=min(19,abs(dt-length*1.13)*.65)
                    if opt.get("layout")=="Reaction":
                        pacing+=momentum(c)
                        deltas=[x["delta"] for x in analysis["points"] if c["start"]<=x["at"]<=c["end"]]
                        # Prefer sustained visual activity over a single isolated scene change.
                        if deltas:
                            pacing+=18*sum(min(v/17,1) for v in deltas)/len(deltas)
                            pacing+=6*min(deltas[0]/40,1)
                        # Include the host's reflection following a reaction.
                        closing=c["quote"].lower()[-108:]
                        if re.search(r"\b(?:actually|finally|realized|turns out|after all|it worked|pala)\b",closing):pacing+=8
                        if re.search(r"\b(?:wait|hold on|hang on|sandali)[.!?,]?$",closing):pacing-=6
            return (pacing+
                c["score"]
                + similarities.get(c["start"], 0) * 50
                + len(tokens(c["quote"]) & tokens(query)) * 14
                + (20 * c["action"] if style == "High-energy" else 0)
            )

        candidates = sorted(
            [c.copy() for c in candidates if lo <= c["start"] < hi],
            key=rank,
            reverse=True,
        )
        if opt.get("fresh", True) or style == "Fresh":
            candidates = [c for c in candidates if fresh(c, p["clips"])]
    if not candidates:
        raise ValueError(
            "No unused moments fit. Shorten the target or turn Fresh only off to make a variation."
        )
    if s.get("engine") in assistance.REMOTE:
        if not opt.get("approved") or s.get("profile")=="Offline":
            p["notice"]="Local signals used. No remote permission for this job."
        else:
            try:
                pos,title,metrics=assistance.analyze(p,candidates,analysis,opt,s,check)
                best=candidates.pop(pos)
                best.update(hook=title or best["hook"],editor=metrics)
                candidates.insert(0,best)
            except (Interrupted,Paused):raise
            except Exception as e:
                msg=str(e)[:160] if isinstance(e, ValueError) and not isinstance(e,json.JSONDecodeError) else "No usable response"
                p["notice"]=s["engine"]+" · "+msg+". Used local signals."
    elif (
        candidates[0]["quote"]
        and s.get("engine", "Signals") != "Signals"
        and s.get("profile") != "Eco" and (s.get("profile")!="Offline" or s.get("engine") in managed.LOCAL and s.get("engine")!=managed.MAG)
    ):
        providers_to_try = [(s.get("engine", "Ollama"), s.get("model", "qwen2.5:1.5b"))]
        if s.get("profile")!="Offline" and providers_to_try[0][0] != "Ollama":
            providers_to_try.append(("Ollama", "qwen2.5:1.5b"))
        for provider, model in providers_to_try:
            try:
                if pc()["available"] < 1.1:
                    raise ValueError("Memory pressure")
                pos, title, metrics = request(
                    candidates, style, prompt, provider, model
                )
                top = candidates[pos]
                if (
                    not (tokens(top["quote"]) & tokens(title))
                    or top.get("score")
                    and top["score"] < candidates[0]["score"] - 8
                ):
                    raise ValueError("Insufficient evidence for headline")
                candidates.pop(pos)
                top.update(hook=title, editor=metrics)
                candidates.insert(0, top)
                break
            except Exception as e:
                p["notice"] = (
                    provider
                    + " unavailable or invalid response. Used local fallback ("
                    + type(e).__name__
                    + ")."
                )
            finally:
                unload(provider, model)
    selected = []
    for c in candidates:
        if fresh(c, selected):
            selected.append(
                dict(
                    c,
                    id=db.uuid.uuid4().hex[:12],
                    ranking=c.get("editor",dict(provider="Signals",model="Local analysis",fallback=p.get("notice",""))),
                    batch=p["batch"] + 1,
                    aspect="Original"
                    if opt.get("editing") != "Find highlights"
                    else "9:16",
                    frame="Fit",
                    preset=s.get("preset", "Studio Mint")
                    if c["quote"] and not p.get("subtitles")
                    else "Off",
                    normalize=True,
                    history=[],
                    revision=1,
                )
            )
            if len(selected) >= count:
                break
    return selected


def fresh(c, old):
    return not any(
        min(x["end"], c["end"]) - max(x["start"], c["start"]) > 0.45
        or (
            len(tokens(c["quote"])) >= 6
            and similar(c["quote"], x.get("quote", "")) > 0.72
        )
        for x in old
    )
