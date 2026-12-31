import json, math, sys, re, time, datetime, os
from pathlib import Path
import storage as db
from intelligence import run, FF, FP, pc, discover, pool, Paused

EXT = {
    ".mp4",
    ".webm",
    ".mov",
    ".mkv",
    ".avi",
    ".m4v",
    ".ts",
    ".mts",
    ".m2ts",
    ".flv",
    ".wmv",
}


def probe(path):
    if path.suffix.lower() not in EXT or not path.is_file():
        raise ValueError("Choose an accessible video file.")
    info = json.loads(
        run(
            [
                FP,
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                path,
            ],
            timeout=50,
        )
    )
    v = next(
        (
            s
            for s in info["streams"]
            if s["codec_type"] == "video"
            and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    if not v:
        raise ValueError("No video stream. Try an MP4 with H.264 video.")
    w, h = v["width"], v["height"]
    if any(abs(i.get("rotation", 0)) % 180 == 90 for i in v.get("side_data_list", [])):
        w, h = h, w
    duration = float(info["format"].get("duration") or v.get("duration") or 0)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Cannot read duration. Check the file for corruption.")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    return dict(
        path=str(path),
        title=path.stem,
        duration=duration,
        width=w,
        height=h,
        audio=a.get("codec_name"),
        codec=v["codec_name"],
        size=path.stat().st_size,
        mtime=path.stat().st_mtime_ns,
        rate=v["avg_frame_rate"],
        subtitles=any(s["codec_type"] == "subtitle" for s in info["streams"]),
    )


def ingest(path, copy, check, title=None, creator="Local", url=None):
    meta = probe(path)
    hash = db.fingerprint(path, check)
    key = hash[:20]
    old = db.get("project", key)
    if old and (Path(old["path"]).exists() or not url):
        if not Path(old["path"]).exists() and not url:
            old.update(path=str(path), mtime=meta["mtime"])
            db.update(old)
        return old
    if title:
        meta["title"] = title
    name = db.slug(meta["title"], 38) + "--" + key
    if copy:
        d = db.ROOT / "Library/Sources" / db.slug(creator, 24) / name
        db.guard(meta["size"])
        d.mkdir(exist_ok=True, parents=True)
        dest = d / ("source" + path.suffix.lower())
        if url:
            if not dest.exists():
                path.rename(dest)
        elif not dest.exists():
            part = dest.with_suffix(".copying")
            try:
                with path.open("rb") as src, part.open("wb") as t:
                    while data := src.read(4 * 1024**2):
                        check()
                        t.write(data)
                if db.fingerprint(part, check) != hash:
                    raise ValueError("Source changed during copy.")
                part.rename(dest)
            finally:
                part.unlink(missing_ok=True)
        if db.fingerprint(dest, check) != hash:
            raise ValueError(
                "Library conflict. Keep both files and choose another location."
            )
        meta.update(path=str(dest), mtime=dest.stat().st_mtime_ns)
    if old:
        old.update(path=meta["path"], mtime=meta["mtime"], managed=True, url=url)
        return db.update(old)
    p = dict(
        meta,
        id=key,
        sha256=hash,
        folder=name,
        creator=creator,
        managed=bool(copy),
        clips=[],
        batch=0,
        url=url,
    )
    folder = db.folder(p)
    folder.mkdir(parents=True, exist_ok=True)
    run(
        [
            FF,
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-ss",
            str(min(8, p["duration"] * 0.19)),
            "-i",
            p["path"],
            "-frames:v",
            "1",
            "-vf",
            "scale=480:-2",
            "-q:v",
            "3",
            folder / "cover.jpg",
        ],
        check,
    )
    return db.update(p)


def verify_source(p, check):
    path = Path(p["path"])
    if not path.exists():
        raise Paused("Source missing. Reconnect the drive or relink in Library.")
    if path.stat().st_mtime_ns != p["mtime"]:
        if db.fingerprint(path, check) != p["sha256"]:
            raise Paused("Source changed. Relink the original before continuing.")
        p["mtime"] = path.stat().st_mtime_ns
        db.update(p)


def analyze(p, opt, s, show, check):
    d = db.folder(p)
    lang = s.get("language", "auto")
    if lang not in ("en", "fil", "tl", "auto", "taglish", "ja", "es"):
        lang = "auto"
    region=None
    if opt.get("editing")=="Range":
        a,b=float(opt["start"]),float(opt["end"])
        if not 0<=a<b<=p["duration"]+.05:raise ValueError("Choose a region within this recording.")
        if b-a<p["duration"]*.9:
            region=(a,b)
            d=d/("range-%d-%d"%(round(a*1000),round(b*1000)))
            d.mkdir(exist_ok=True)
    sig = d / "signals-v2.json"
    speech = d / ("whisper-small-" + lang + "-v3.json")
    start = time.perf_counter()
    p["reused"] = sig.exists() and (speech.exists() or not p["audio"])
    before = psummary()

    def calculate(target, command, primary=False):
        with db.scratch(
            max(32 * 1024**2, int(p["duration"] * 12000)),
            s,
            psummary() - before > 2400,
            primary,
        ) as (temp, valid):

            def during():
                check()
                valid()

            out = temp / ("points.json" if target == sig else "speech.json")
            run(
                [
                    sys.executable,
                    "-B",
                    db.APP / "api/analysis_worker.py",
                    *command,
                    out,
                ],
                during,
                env=dict(os.environ,FUZZLE_RANGE=f"{a},{b}" if region else ""),
                timeout=28800,
            )
            p["scratch"] = str(temp.parent)
            data = db.load(out)
            if not data:
                raise ValueError("Analysis did not finish.")
            db.write(target, data)

    def compute(target, command):
        try:
            calculate(target, command)
        except (OSError, RuntimeError):
            if not s.get("assistant"):
                raise
            show("Retrying on primary", 40)
            calculate(target, command, True)

    if not sig.exists():
        show("Measuring scenes, faces and audio", 15)
        compute(sig, ["signals", p["path"], p["duration"], int(bool(p["audio"]))])
    data = db.load(sig)
    if p["audio"] and max(data["energy"], default=0) > 0.0004 and not speech.exists():
        show("Transcribing locally", 35)
        hw = pc()
        profile = s.get("profile")
        gpu = hw.get("free", 0) > 1250 and hw.get("temp", 100) < 80 and profile != "Eco"
        beam = (
            5
            if profile in ["Ultra Quality", "Quality"]
            else 1
            if profile == "Eco"
            else 3
        )
        for dev in ["cuda", "cpu"] if gpu else ["cpu"]:
            try:
                compute(
                    speech,
                    ["asr", p["path"], dev, lang, beam, 2 if profile == "Eco" else 3],
                )
                break
            except RuntimeError:
                if dev == "cpu":
                    raise
                show("CUDA unavailable · using CPU", 38)
    data.update(db.load(speech, {"segments": []}))
    p["analysis"] = dict(
        language=data.get("language"),
        device=data.get("device"),
        asrSeconds=data.get("seconds"),
        version=2,
        lang=lang,
    )
    if region:
        for pt in data["points"]:pt["at"]+=a
        for part in data["segments"]:
            for x in [part]+part["words"]:
                x["start"]=min(b,round(a+x["start"],4))
                x["end"]=min(b,round(a+x["end"],4))
        data["energy"]=[0]*int(a*4)+data["energy"]+[0]*max(0,int((p["duration"]-b)*4))
        data["region"]=region
    import autocut
    autocut.settings(opt,p["duration"])
    data["poolLength"] = max(8,min(150,int(opt.get("length",30))))
    data["candidates"] = pool(data, p["duration"], data["poolLength"])
    db.write(d / "analysis.json", data)
    show(
        "Ranking complete moments" if not p["reused"] else "Reusing saved analysis", 75
    )
    clips = discover(p, data, opt, s, check)
    covered=len(data["energy"])/4
    if not region and p.get("audio") and 1<covered<p["duration"]-3:
        p["notice"]=(p.get("notice","")+" Audio ends at %d:%02d. Later frames have no recorded dialogue."%(covered//60,covered%60)).strip()
    import timeline
    for n,clip in enumerate(clips):
        check()
        show(f"Editing moment {n+1} of {len(clips)}", 76+int(n*18/len(clips)))
        if region:clip["analysisFolder"]=d.name
        timeline.create(p,clip,data,opt)
        if clip.get("timeline") and (opt.get("finish")=="Spotlight" or clip.get("ranking",{}).get("vision")):
            import director
            director.polish(p,clip,data,opt,check)
            if opt.get("streamPreset") and opt.get("finish")=="Spotlight" and clip["timeline"]["layout"]=="Reaction":
                director.finish_sequence(clip,{})
        autocut.apply(p,clip,data,opt,check)
        if opt.get("spread") or len(clips)>1:
            poster = db.folder(p) / ("moment-"+clip["id"]+".jpg")
            try:
                run([FF,"-nostdin","-loglevel","error","-ss",clip["start"]+.32,"-threads","1","-i",p["path"],
                     "-frames:v","1","-vf","scale=480:-2","-q:v","4","-y",poster],check,timeout=15)
                if poster.is_file():
                    clip["poster"]=clip["id"]
                    db.save("poster",clip["id"],dict(path=str(poster)))
            except (ValueError,OSError,RuntimeError):
                check()
    check()
    with db.LOCK:
        latest = db.project(p["id"])
        for key in ("favorite", "collection"):
            if key in latest:
                p[key] = latest[key]
        p.update(
            batch=latest["batch"] + 1,
            clips=clips + latest["clips"],
            elapsed=round(time.perf_counter() - start, 2),
        )
        db.update(p)
    return clips


def psummary():
    import psutil

    counts = psutil.disk_io_counters()
    return getattr(counts, "read_time", 0) + getattr(counts, "write_time", 0)


def stamp(x):
    t = max(0, round(x * 100))
    return f"{t // 360000}:{t // 6000 % 60:02}:{t // 100 % 60:02}.{t % 100:02}"


def escape(s):
    return re.sub(r"[\\{}\r\n]", "", s)


def captions(c, words, w, h, file):
    scale = min(w / 1080, h / 1100)
    fs = max(14, round(62 * scale))
    base = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Studio,Segoe UI,{fs},&H00FFFFFF,&H00FFFFFF,&H00191818,&H80000000,-1,0,0,0,100,100,0,0,1,{max(1, fs * 0.062):.2f},2,2,12,12,{round(h * 0.19)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []

    def event(a, b, text):
        if b > a:
            events.append(f"Dialogue: 0,{stamp(a)},{stamp(b)},Studio,,0,0,0,,{text}\n")

    if c.get("showHook"):
        import textwrap

        title = r"\N".join(
            textwrap.wrap(escape(c["hook"]), max(12, int(w * 0.78 / (fs * 0.55))))[:3]
        )
        event(0, min(3.2, c["end"] - c["start"]), r"{\an8\fad(110,180)}" + title)
    if c.get("preset") != "Off":
        color = {
            "Studio Ember": "80C1FF",
            "Studio Mint": "B2F5A1",
            "Paper": "FFFFFF",
        }.get(c.get("preset"), "FFFFFF")
        groups = []
        for t in words:
            if (
                not groups
                or len(groups[-1]) >= 4
                or len(" ".join(a["word"] for a in groups[-1] + [t]))
                > int(w * 0.80 / (fs * 0.59))
                or t["start"] - groups[-1][-1]["end"] > 0.45
            ):
                groups.append([])
            groups[-1].append(t)
        for g in groups:
            for i, t in enumerate(g):
                a = max(0, t["start"] - c["start"])
                b = (
                    min(c["end"], g[i + 1]["start"] if i + 1 < len(g) else t["end"])
                    - c["start"]
                )
                line = " ".join(
                    (
                        r"{\c&H"
                        + color
                        + r"&\fscx104\fscy104}"
                        + escape(x["word"])
                        + r"{\r}"
                    )
                    if j == i
                    else escape(x["word"])
                    for j, x in enumerate(g)
                )
                event(a, b, line)
    file.write_text(base + "".join(events), encoding="utf-8-sig")
    return bool(events)


def clip_analysis(p,c):
    base=db.folder(p)
    tag=(c or {}).get("analysisFolder","")
    if re.fullmatch(r"range-\d+-\d+",tag):base=base/tag
    return db.load(base/"analysis.json",{})
def render(p, c, s, show, check, draft=False):
    verify_source(p, check)
    a, b = round(float(c["start"]), 3), round(float(c["end"]), 3)
    if not 0 <= a < b <= p["duration"] + 0.05:
        raise ValueError("Invalid clip range")
    start = time.perf_counter()
    data = clip_analysis(p,c)
    for key in ("segments","energy","points"):data.setdefault(key,[])
    words = [
        w
        for w in c.get("words", [w for t in data["segments"] for w in t["words"]])
        if w["end"] > a and w["start"] < b
    ]
    if c["aspect"] == "Original":
        k = min(1, (960 if draft else 8192) / max(p["width"], p["height"]))
        w, h = [max(2, round(x * k / 2) * 2) for x in [p["width"], p["height"]]]
    else:
        w, h = {
            "9:16": (1080, 1920),
            "16:9": (1920, 1080),
            "1:1": (1080, 1080),
            "4:5": (1080, 1350),
        }[c["aspect"]]
        if draft:
            w //= 2
            h //= 2
    if c.get("timeline"):
        scale=1 if draft else {"720p":2/3,"1440p":4/3,"2160p":2}.get(c["timeline"].get("outputSize"),1)
        w,h=2*round(w*scale/2),2*round(h*scale/2)
    db.guard(int((b - a) * 2e6 * max(1,w*h/2073600) + 10e6))
    if draft:
        dest = db.folder(p) / "Previews"
    else:
        dest = (
            db.ROOT
            / "Exports"
            / p["folder"]
            / datetime.date.today().isoformat()
            / f"batch-{c['batch']:03}"
        )
    dest.mkdir(exist_ok=True, parents=True)
    ident = db.uuid.uuid4().hex[:12]
    title = db.slug(c["hook"], 32)
    out = dest / f"{title} {int(a)}-{int(b)}s v{c['revision']:02} {ident[:6]}.mp4"
    part = dest / (ident + ".partial.mp4")
    subs = dest / (ident + ".ass")

    def clean():
        subs.unlink(missing_ok=True)
        part.unlink(missing_ok=True)

    try:
        show("Composing frame and captions", 12)
        if c.get("timeline"):
            import timeline
            inputs,graph,maps,total=timeline.compile_graph(p,c,words,w,h,subs)
            b=a+total
            audio=True
        else:
            use = captions(c, words, w, h, subs)
            fit = f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2"
            fill = f"scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={w}:{h}"
            focus = max(0, min(1, float(c.get("focus", 50)) / 100))
            if c["frame"] == "Split":
                graph = f"[0:v]split=2[l][r];[l]crop=iw/2:ih:0:0,scale={w}:{h // 2}:force_original_aspect_ratio=increase,crop={w}:{h // 2}[x];[r]crop=iw/2:ih:iw/2:0,scale={w}:{h // 2}:force_original_aspect_ratio=increase,crop={w}:{h // 2}[y];[x][y]vstack"
            elif c["frame"] == "Fit" and abs(p["width"] / p["height"] - w / h) > 0.02:
                graph = f"[0:v]split=2[full][matte];[matte]scale={max(2, w // 8 * 2)}:{max(2, h // 8 * 2)}:force_original_aspect_ratio=increase,crop={w // 8 * 2}:{h // 8 * 2},boxblur=12:2,eq=brightness=-0.17,scale={w}:{h}[bg];[full]{fit}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
            else:
                x = f"{focus:.3f}*iw-ow/2"
                if c["frame"] == "Track":
                    centers = [
                        (pt["at"] - a, pt["faces"][0])
                        for pt in data["points"]
                        if a <= pt["at"] < b and pt["faces"]
                    ]
                    for t, v in reversed(centers[:75]):
                        x = f"if(lt(t,{t:.2f}),{v:.3f}*iw-ow/2,{x})"
                graph = f"[0:v]{fill}:'max(0,min(iw-ow,{x}))':(ih-oh)/2"
            inputs = ["-ss", a, "-t", round(b - a, 3), "-i", p["path"]]
            idx = 1
            if c.get("broll"):
                roll = Path(c["broll"])
                probe(roll)
                at = max(0, float(c.get("placement", 1)))
                inputs += ["-t", 4, "-i", roll]
                graph += f"[main];[{idx}:v]{fill},setpts=PTS-STARTPTS+{at}/TB[insert];[main][insert]overlay=eof_action=pass:enable='between(t,{at},{at + 4})'"
                idx += 1
            graph += ",setsar=1"
            if c.get("dynamic"):
                graph += f",scale=iw*1.04:ih*1.04,crop={w}:{h},fade=in:d=0.15,fade=out:st={max(0, b - a - 0.2)}:d=0.2"
            if use:
                graph += ",ass=" + subs.name
            graph += ",format=yuv420p[v]"
            maps = ["-map", "[v]"]
            audio = bool(p["audio"])
            aud = "aresample=async=1:first_pts=0"
            if c.get("normalize"):
                aud += ",dynaudnorm=f=150:g=7:p=0.93:m=5,alimiter=limit=0.95:latency=1"
            if c.get("voice"):
                voice = Path(c["voice"])
                if (
                    voice.suffix.lower()
                    not in [".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"]
                    or not voice.is_file()
                ):
                    raise ValueError("Select a local narration file.")
                inputs += ["-i", voice]
                delay = int(max(0, float(c.get("voiceAt", 0))) * 1000)
                graph += f";[{idx}:a]adelay={delay}:all=1,apad[narr]"
                if audio:
                    graph += f";[narr]asplit[n1][n2];[0:a]{aud}[orig];[orig][n1]sidechaincompress=threshold=0.025:ratio=7:release=300[duck];[duck][n2]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[mix]"
                maps += ["-map", "[mix]" if audio else "[narr]"]
                audio = True
            elif audio:
                maps += ["-map", "0:a:0", "-af", aud]
            if audio:
                maps += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        hw = pc()
        codec = c.get("codec", "H.264")
        enc = "av1" if codec == "AV1" else "hevc" if codec == "HEVC" else "h264"
        nv = (
            hw.get("free", 0) > 480
            and hw.get("temp", 99) < 81
            and enc != "av1"
            and s.get("encoder") != "CPU"
        )
        for gpu in [True, False] if nv else [False]:
            opts = (
                [
                    "-c:v",
                    enc + "_nvenc",
                    "-preset",
                    "p4",
                    "-cq",
                    "25" if draft else "19",
                    "-b:v",
                    "0",
                ]
                if gpu
                else [
                    "-c:v",
                    dict(h264="libx264", hevc="libx265", av1="libsvtav1")[enc],
                    "-crf",
                    "24" if draft else "19",
                    "-preset",
                    "10" if enc == "av1" else "veryfast",
                    "-threads",
                    "3",
                ]
            )
            if not c.get("cadence"):
                opts += ["-r", "30", "-fps_mode", "cfr"]
            show("Rendering · " + opts[1], 38)
            try:
                run(
                    [
                        FF,
                        "-nostdin",
                        "-v",
                        "error",
                        "-y",
                        "-filter_complex_threads",
                        "2",
                        "-threads",
                        "2",
                        *inputs,
                        "-filter_complex",
                        graph,
                        *maps,
                        *opts,
                        "-t",
                        round(b - a, 3),
                        "-movflags",
                        "+faststart",
                        part.name,
                    ],
                    check,
                    28800,
                    dest,
                )
                break
            except RuntimeError:
                if not gpu:
                    raise
        show("Checking every frame", 85)
        meta = probe(part)
        if (
            (meta["width"], meta["height"]) != (w, h)
            or abs(meta["duration"] - (b - a)) > 0.25
            or bool(meta["audio"]) != audio
        ):
            raise ValueError("Stream validation failed. No file was published.")
        run(
            [
                FF,
                "-v",
                "error",
                "-xerror",
                "-threads",
                "3",
                "-i",
                part,
                "-f",
                "null",
                "-",
            ],
            check,
            28800,
        )
        check()
        db.guard()
        part.rename(out)
        meta.update(
            id=ident,
            path=str(out),
            title=title,
            project=p["id"],
            clip=c["id"],
            settings={k: v for k, v in c.items() if k != "history"},
            source=p["path"],
            hash=p["sha256"],
            analysis=p.get("analysis",""),
            encoder=opts[1],
            seconds=round(time.perf_counter() - start, 2),
            draft=draft,
        )
        db.write(out.with_suffix(".json"), meta)
        db.save("preview" if draft else "export", ident, meta)
        return ident
    finally:
        clean()
