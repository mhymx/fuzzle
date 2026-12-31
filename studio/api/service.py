"""Private desktop server, durable serial queue and component endpoints."""

import json, os, sys, subprocess, threading, time, uuid, re, traceback, webbrowser, urllib.parse, secrets, base64, wave, urllib.request
from pathlib import Path
import uvicorn, psutil
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import storage as db, intelligence as ai, media, providers, assistance
from intelligence import run, FF, Paused, Interrupted

db.configure()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
key = os.environ.pop("FUZZLE_KEY")
port = int(os.environ["FUZZLE_PORT"])
host = "127.0.0.1:" + str(port)
machine = {}
drives = []
wake = threading.Event()
stop = threading.Event()
busy = ""


def hardware():
    global drives, machine
    while not stop.is_set():
        try:
            machine = ai.pc()
            if not drives:
                out = run(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        r"""$all=Get-PhysicalDisk; @(Get-Partition | Where-Object {$_.DriveLetter -match '[A-Z]'} | ForEach-Object {$n=$_.DiskNumber;$v=Get-Volume -DriveLetter $_.DriveLetter;[pscustomobject]@{drive="$($_.DriveLetter):\";disk=$n;label=$v.FileSystemLabel;type=[string]($all | Where-Object DeviceId -eq $n).MediaType}})|ConvertTo-Json -Compress""",
                    ],
                    timeout=30,
                )
                rows = json.loads(out)
                drives = rows if isinstance(rows, list) else [rows]
        except Exception:
            pass
        stop.wait(6 if busy else 18)


def urlcheck(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ["https", "http"] or not u.hostname or u.username or u.password:
        raise ValueError("Paste a full public http or https video link.")
    if db.prefs().get("profile") == "Offline":
        raise ValueError(
            "Offline profile is active. Use a local file or change profile."
        )
    return url


def ytdl(url, opts, check, progress=lambda a, b: None):
    cmd = [
        sys.executable,
        "-B",
        "-m",
        "yt_dlp",
        "--ignore-config",
        "--no-cache-dir",
        "--no-playlist",
        "--no-warnings",
        "--no-call-home",
        "--socket-timeout",
        "15",
        "--retries",
        "3",
        "--ffmpeg-location",
        str(db.APP / "bin"),
        "--encoding",
        "utf-8",
        *opts,
        "--",
        urlcheck(url),
    ]
    if "-J" in opts:
        return json.loads(run(cmd, check, 85))
    p = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        creationflags=db.HIDE,
    )
    last = []

    def read():
        for line in p.stdout:
            t = line.decode("utf8", "replace").strip()
            match = re.search(r"\[download\]\s+([\d.]+)%", t)
            if match:
                progress(
                    t.replace("[download]", "").strip()[:100],
                    min(85, int(float(match[1]) * 0.85)),
                )
            if t.startswith("ERROR:"):
                last.append(t[:180])

    t = threading.Thread(target=read, daemon=True)
    t.start()
    try:
        while p.poll() is None:
            check()
            time.sleep(0.4)
        t.join(timeout=1)
        if p.returncode:
            raise ValueError(
                re.sub(r"https?://\S+", "[link]", last[-1])
                if last
                else "Download refused or unavailable. Check access and try again."
            )
    finally:
        if p.poll() is None:
            try:
                for child in psutil.Process(p.pid).children(recursive=True):
                    child.kill()
            except psutil.Error:
                pass
            p.kill()


def download(opt, check, show):
    url = opt["url"]
    old = next(
        (
            p
            for p in db.items("project")
            if p.get("url") == url and Path(p["path"]).exists()
        ),
        None,
    )
    if old:
        return old
    meta = opt.get("meta", {})
    db.guard(int(meta.get("size") or 0))
    path = (
        db.ROOT
        / "Cache"
        / ("download-" + db.hashlib.sha256(url.encode()).hexdigest()[:20])
    )
    path.mkdir(exist_ok=True)
    height = int(opt.get("quality", 1080))
    show("Starting download", 3)
    ytdl(
        url,
        [
            "--continue",
            "--newline",
            "--windows-filenames",
            "--no-overwrites",
            "--merge-output-format",
            "mp4",
            "-f",
            f"bv*[height<={height}]+ba/b[height<={height}]/b",
            "-o",
            str(path / "asset.%(ext)s"),
        ],
        check,
        show,
    )
    files = [f for f in path.iterdir() if f.suffix in media.EXT and f.stem == "asset"]
    if not files:
        raise ValueError("No complete video. Retry or use a supported direct link.")
    p = media.ingest(
        files[0],
        True,
        check,
        meta.get("title"),
        meta.get("creator") or "Downloads",
        url,
    )
    if (
        files[0].exists()
        and Path(p["path"]) != files[0]
        and db.fingerprint(files[0], check) == p["sha256"]
    ):
        files[0].unlink()
    return p


def benchmark(opt, show, check):
    tests = [
        ("English", "Why do good edits work? Start with a change.", "A quiet room."),
        (
            "Filipino",
            "Paano gumawa ng magandang video? Alisin ang mahabang simula.",
            "Nasa mesa ang tasa.",
        ),
        (
            "Taglish",
            "Ang trick sa video editing is listen first. Check mo ang audio.",
            "Tahimik ang room.",
        ),
    ]
    if opt.get("project"):
        p = db.project(opt["project"])
        a = db.load(db.folder(p) / "analysis.json", {})
        actual = [x for x in a.get("candidates", []) if x["quote"]]
        if actual:
            tests.insert(0, ("Recording", actual[0]["quote"], actual[-1]["quote"]))
    results = []
    engine = opt.get("engine", "Ollama")
    model = opt.get("model", "qwen2.5:1.5b")
    ai.unload(engine, model)
    try:
        for i, (lang, quote, other) in enumerate(tests):
            check()
            show("Testing " + lang, 10 + i * 20)
            if machine.get("available", 3) < 1:
                raise Paused("Free memory before benchmarking.")
            c = [
                dict(start=0, end=15, quote=quote),
                dict(start=18, end=32, quote=other),
            ]
            ix, title, m = ai.request(
                c, "educational", "Select a practical editing tip", engine, model
            )
            results.append(
                dict(
                    m,
                    language=lang,
                    choice=ix,
                    hook=title,
                    valid=True,
                    start=c[ix]["start"],
                    end=c[ix]["end"],
                )
            )
            db.save(
                "bench",
                engine + model,
                dict(model=model, engine=engine, rows=results, hardware=machine),
            )
    finally:
        ai.unload(engine, model)


def process(j):
    id = j["id"]
    started = time.monotonic()

    def check():
        flag = db.get("job", id)["state"]
        if flag == "cancelled":
            raise Interrupted()
        if stop.is_set() or flag == "paused":
            raise Paused("Paused · saved completed stages")
        db.guard()

    def show(msg, pct):
        with db.LOCK:
            check()
            j.update(message=msg, percent=pct)
            db.save("job", id, j)

    opt = j["options"]
    s = db.prefs()
    kind = j["kind"]
    show("Preparing", 1)
    if kind == "Check Kilo":
        show("Verifying Kilo CLI sign-in and free model",12)
        assistance.probe(check)
    elif kind == "Benchmark":
        if s.get("profile") == "Offline" and opt.get("engine") not in providers.LOCAL:
            raise ValueError("Use a bundled GGUF engine in Offline mode.")
        benchmark(opt, show, check)
    elif kind == "Set up provider":
        name=opt["name"]
        if name in assistance.LABELS:
            if s.get("profile")=="Offline":raise ValueError("Offline selected. Check Kilo in Models when ready.")
            show("Checking Kilo sign-in and availability",12)
            assistance.probe(check)
            if not any(x["id"]==name for x in assistance.state(assistance.KILO).get("offers",[])):raise ValueError("That model is unavailable. Choose another model in Settings.")
            engine=assistance.KILO
        elif name=="Signals":engine="Signals";name=""
        else:
            if name not in providers.CATALOG:raise ValueError("Choose a supported model.")
            if not providers.path(name).exists():providers.fetch(name,check,show)
            providers.verify(name)
            engine=providers.MAG if name.startswith("LFM") else providers.CPU
            if not providers.installed(engine):raise ValueError("Missing local engine. Choose another runtime.")
        check()
        with db.LOCK:
            latest=db.prefs()
            if (latest.get("engine"),latest.get("model"))==(s.get("engine"),s.get("model")):
                latest.update(engine=engine,model=name)
                db.save("prefs","user",latest)
    elif kind == "Start runtime":
        engine=opt["engine"]
        if engine not in providers.LOCAL or (engine==providers.MAG and s.get("profile")=="Offline"):raise ValueError("Choose a local offline runtime.")
        show("Starting "+engine,20)
        providers.start(engine,opt["model"])
    elif kind == "Install model":
        providers.fetch(opt["name"], check, show)
    elif kind == "Relocate":
        show("Copying and verifying your library", 10)
        db.relocate(opt["path"])
    else:
        if kind in ["Import", "Download"]:
            if kind == "Import":
                show("Checking media and duplicates", 5)
                p = media.ingest(Path(opt["path"]), opt.get("copy", False), check)
            else:
                p = download(opt, check, show)
            j.update(project=p["id"], message="Ready for Auto Edit")
        else:
            p = db.project(opt["project"])
            j["project"] = p["id"]
            if kind != "Relink":
                media.verify_source(p, check)
            if kind == "Auto Edit":
                existing = next(
                    (c for c in p["clips"] if c["id"] == j.get("clip")), None
                )
                if existing:
                    clips = [existing]
                elif opt.get("recreate"):
                    original=db.get("export",opt["recreate"],{})
                    if original.get("project")!=p["id"] or original.get("hash")!=p["sha256"]:
                        raise ValueError("Choose a verified export made from the same recording.")
                    clip=validate(dict(original["settings"]),p)
                    clip.update(id=uuid.uuid4().hex[:12],revision=1,history=[],recreatedFrom=original["id"])
                    p["batch"]+=1
                    clip["batch"]=p["batch"]
                    if opt.get("dress") and clip.get("timeline"):
                        import director
                        old=clip["timeline"].copy()
                        hook=clip["hook"]
                        director.polish(p,clip,media.clip_analysis(p,clip),{},check)
                        clip["hook"]=hook
                        for k in ["composition","camX","camY","camW","camH","gameX","gameY","gameW","gameH","camera","cameraOn","cameraX","cameraY","mask","cuts","outputRate","keys","split","side","panel","overlays"]:
                            if k in old:clip["timeline"][k]=old[k]
                        if old.get("cues"):clip["timeline"]["cues"]=old["cues"]+clip["timeline"]["cues"]
                    clips=[clip]
                    p["clips"].insert(0,clip)
                    p["reused"]=True
                    db.update(p)
                else:
                    clips = media.analyze(p, opt, s, show, check)
                j.update(clip=clips[0]["id"], reused=p["reused"], ranking=clips[0].get("ranking"),studio=bool(clips[0].get("timeline")))
                j["momentCount"]=len(clips)
                if opt.get("renderAll"):
                    # Stable child IDs prevent duplicate renders after a restart.
                    batch = [c for c in p["clips"] if c["batch"]==clips[0]["batch"]]
                    with db.LOCK:
                        for c in batch:
                            child=j["id"]+"-"+c["id"]
                            if not db.get("job",child,{}):
                                db.save("job",child,dict(id=child,kind="Export",project=p["id"],
                                    options=dict(project=p["id"],clip=c),state="queued",message="Waiting",
                                    title=c["hook"],percent=0))
                    wake.set()
                elif opt.get("preview", True) and not opt.get("spread"):
                    show("Preparing preview", 94)
                    j["preview"] = media.render(
                        p, clips[0], s, lambda t, v: show(t, 94 + v // 20), check, True
                    )
            elif kind in ("Export", "Preview"):
                j["clip"] = opt["clip"]["id"]
                j["result"] = media.render(
                    p, opt["clip"], s, show, check, kind == "Preview"
                )
            elif kind == "Relink":
                path = Path(opt["path"])
                if db.fingerprint(path, check) != p["sha256"]:
                    raise ValueError(
                        "This file doesn't match the original. Select the same video."
                    )
                p.update(path=str(path), mtime=path.stat().st_mtime_ns, managed=False)
                db.update(p)
            elif kind == "Proxy":
                d = db.folder(p)
                db.guard(int(p["duration"] * 512000))
                show("Building 720p editing proxy", 20)
                run(
                    [
                        FF,
                        "-v",
                        "error",
                        "-y",
                        "-i",
                        p["path"],
                        "-vf",
                        "scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
                        "-c:v",
                        "libx264",
                        "-threads",
                        "3",
                        "-preset",
                        "veryfast",
                        "-crf",
                        "25",
                        "-c:a",
                        "aac",
                        "-movflags",
                        "+faststart",
                        d / "proxy.partial.mp4",
                    ],
                    check,
                    28800,
                )
                (d / "proxy.partial.mp4").replace(d / "proxy.mp4")
                p["proxy"] = True
                db.update(p)
        j["title"] = p["title"]
    j.update(
        state="done",
        message="Completed",
        percent=100,
        seconds=round(time.monotonic() - started, 2),
    )


def worker():
    global busy
    pending=db.HOME/"pending-provider.json"
    if pending.is_file():
        settings=db.load(pending,{})
        selection=settings.get("selected","Keep")
        if selection!="Keep":
            name={"Kilo":assistance.NEMOTRON,"Ultra":assistance.ULTRA,"Particle":assistance.PARTICLE,"Signals":"Signals"}.get(selection,settings.get("model",""))
            leader="setup-"+str(pending.stat().st_mtime_ns)
            if not db.get("job",leader):
                db.save("job",leader,dict(id=leader,kind="Set up provider",title=name,options=dict(name=name),state="queued",message="Checking provider",percent=0))
        pending.unlink(missing_ok=True)
    for j in db.items("job"):
        if j["state"] == "working":
            if j.get("options",{}).get("approved"):
                j.update(state="cancelled",message="Remote job interrupted. Review again before sending.")
            else:j["state"] = "queued"
            db.save("job", j["id"], j)
    while not stop.is_set():
        try:
            with db.LOCK:
                job = next(
                    (j for j in reversed(db.items("job")) if j["state"] == "queued"),
                    None,
                )
                if job:
                    busy = job["id"]
                    job.update(state="working",startedAt=time.time())
                    db.save("job", busy, job)
            if not job:
                wake.wait(15)
                wake.clear()
                continue
            try:
                while machine.get("temp", 0) >= 82 or machine.get("available", 2) < 0.8:
                    job.update(message="Cooling down or waiting for memory")
                    if db.get("job", busy)["state"] != "working" or stop.is_set():
                        raise Paused("Interrupted while waiting")
                    db.save("job", busy, job)
                    time.sleep(3)
                process(job)
            except Interrupted:
                job.update(state="cancelled", message="Cancelled")
            except (Paused, OSError) as e:
                job.update(state="paused", message=str(e)[:200])
            except Exception as e:
                job.update(
                    state="error",
                    message=str(e)[:230] or "Unable to process this file.",
                )
                with (db.ROOT / "Reports" / "errors.log").open(
                    "a", encoding="utf8"
                ) as f:
                    f.write(
                        str(job["kind"])
                        + " "
                        + str(type(e).__name__)
                        + " "
                        + str(traceback.extract_tb(e.__traceback__)[-1].lineno)
                        + "\n"
                    )
            with db.LOCK:
                if db.get("job", busy)["state"] != "cancelled":
                    db.save("job", busy, job)
        except (OSError, db.sqlite3.Error):
            stop.wait(4)
        finally:
            busy = ""


def compact(j):
    return {k: v for k, v in j.items() if k != "options"}


def light(p):
    return dict(
        {k: v for k, v in p.items() if k != "clips"},
        clips=[
            {k: v for k, v in c.items() if k not in ("history", "words")}
            for c in p["clips"]
        ],
    )


def getdrives():
    d = []
    for item in drives or [dict(drive=db.ROOT.anchor, disk="?", type="Unknown")]:
        try:
            d.append(
                dict(
                    item,
                    **db.drive_budget(item["drive"]),
                    serial=db.volume(item["drive"]),
                )
            )
        except OSError:
            pass
    return d


@app.middleware("http")
async def gate(request: Request, call_next):
    if request.headers.get("host") != host:
        return JSONResponse({"error": "Invalid host"}, 403)
    if request.url.path.startswith(("/api", "/file")):
        token = request.headers.get("X-Studio") or request.query_params.get("k", "")
        if (
            not secrets.compare_digest(token, key)
            or request.headers.get("origin", "http://" + host) != "http://" + host
        ):
            return JSONResponse({"error": "Open the desktop app again."}, 403)
    r = await call_next(request)
    r.headers.update(
        {
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'",
        }
    )
    return r


@app.get("/api/state")
def state():
    try:
        return dict(
            projects=[light(p) for p in db.items("project")],
            prefs=db.prefs(),
            jobs=[compact(x) for x in db.items("job", 60)],
            exports=db.items("export"),
            previews=db.items("preview", 60),
            pc=machine,
            drives=getdrives(),
            primary=str(db.ROOT),
            remote=assistance.summary(),
            bench=db.items("bench"),
            station=(db.HOME.parent / "SupoClip/Start-SupoClip.cmd").exists(),
        )
    except Exception:
        raise HTTPException(503, "Library unavailable. Reconnect your primary drive.")


@app.get("/file/{kind}/{i}")
def file(kind: str, i: str):
    if kind=="sound" and re.fullmatch(r"(?:fx|bed)\d{2}",i):f=db.APP/"Sounds"/(i+".mp3")
    elif kind in ("preview", "export", "voice", "sheet", "poster"):
        f = Path(db.get(kind, i, {})["path"])
    elif kind in ["cover", "proxy", "source"]:
        p = db.project(i)
        f = (
            Path(p["path"])
            if kind == "source"
            else db.folder(p) / ("proxy.mp4" if kind == "proxy" else "cover.jpg")
        )
    else:
        raise HTTPException(404)
    if not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


def validate(c, p):
    if not 0 <= float(c["start"]) < float(c["end"]) <= p["duration"] + 0.05:
        raise ValueError("Adjust the in and out points.")
    for t in c.get("words", []):
        if not 0 <= float(t["start"]) <= float(t["end"]) <= p["duration"] + 0.5:
            raise ValueError("Check word timing.")
    return c


def voice(o):
    script = o["script"][:3500].strip()
    if not script:
        raise ValueError("Write a script first.")
    ident = uuid.uuid4().hex
    d = db.folder(db.project(o["project"]))
    f = d / (ident + ".wav")
    if o.get("cloud"):
        if (
            db.prefs().get("profile") == "Offline"
            or not o.get("approved")
            or not db.prefs().get("cloud")
        ):
            raise ValueError("Enable cloud and confirm usage first.")
        api = os.getenv("GEMINI_API_KEY")
        if not api:
            raise ValueError("No Gemini key in the desktop process environment.")
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent"
        body = {
            "contents": [{"parts": [{"text": script}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}
                },
            },
        }
        req = urllib.request.Request(
            url,
            json.dumps(body).encode(),
            {"Content-Type": "application/json", "x-goog-api-key": api},
        )
        with urllib.request.urlopen(req, timeout=80) as r:
            raw = json.load(r)["candidates"][0]["content"]["parts"][0]["inlineData"][
                "data"
            ]
        with wave.open(str(f), "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", "NONE"))
            w.writeframes(base64.b64decode(raw))
    else:
        run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                r"""Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate=[int]$env:FC_RATE; $s.SetOutputToWaveFile($env:FC_WAV); $s.Speak($env:FC_TEXT); $s.Dispose()""",
            ],
            env=dict(
                os.environ,
                FC_TEXT=script,
                FC_WAV=str(f),
                FC_RATE=str(max(-5, min(5, int(o.get("speed", 0))))),
            ),
        )
    return db.save("voice", ident, dict(id=ident, path=str(f)))


@app.post("/api/{op}")
def action(op: str, o: dict):
    global drives
    try:
        if op == "queue":
            kind = o.pop("kind")
            if kind not in [
                "Auto Edit",
                "Import",
                "Download",
                "Export",
                "Preview",
                "Benchmark",
                "Relink",
                "Proxy",
                "Relocate",
                "Install model",
                "Start runtime","Check Kilo","Set up provider",
            ]:
                raise ValueError("Unknown job")
            if kind=="Set up provider" and o.get("name") not in providers.CATALOG:raise ValueError("Choose a local model.")
            if kind == "Relocate" and (
                busy or any(x["state"] == "queued" for x in db.items("job"))
            ):
                raise ValueError("Finish queued work first.")
            if kind=="Auto Edit" and o.get("recreate") and o.get("approved"):raise ValueError("Recreation runs locally.")
            if kind=="Auto Edit" and o.get("approved"):
                prefs=db.prefs()
                if prefs.get("engine") not in assistance.REMOTE or prefs.get("engine")!=o.get("consentFor"):raise ValueError("Provider changed. Review your selection.")
                if o.get("approvedModel")!=prefs.get("model"):raise ValueError("Model changed. Verify the selection.")
                if prefs["engine"]==assistance.CUSTOM and o.get("approvedUrl")!=prefs.get("endpoint"):raise ValueError("Endpoint changed.")
                if prefs["engine"]==assistance.KILO and prefs["model"]==assistance.ULTRA and not o.get("paidApproved"):raise ValueError("Paid approval missing.")
            if kind in ["Export", "Preview"]:
                o["clip"] = validate(o["clip"], db.project(o["project"]))
            i = uuid.uuid4().hex[:12]
            db.save(
                "job",
                i,
                dict(
                    id=i,
                    kind=kind,
                    options=o,
                    state="queued",
                    message="Waiting",
                    title=Path(o.get("path", "")).name,
                    percent=0,
                ),
            )
            wake.set()
            return {"id": i}
        if op == "job":
            with db.LOCK:
                j = db.get("job", o["id"])
                if (
                    o["state"] not in ("paused", "queued", "cancelled")
                    or j["state"] == "done"
                ):
                    raise ValueError("Already finished.")
                if busy == j["id"] and o["state"] == "queued":
                    raise ValueError("Wait for the worker to pause.")
                j.update(state=o["state"], message=o["state"])
                db.save("job", j["id"], j)
                wake.set()
            return True
        if op == "url":
            x = ytdl(o["url"], ["-J", "--skip-download"], lambda: None)
            return dict(
                title=x.get("title"),
                creator=x.get("uploader"),
                duration=x.get("duration"),
                height=x.get("height"),
                size=x.get("filesize") or x.get("filesize_approx"),
                site=x.get("extractor"),
            )
        if op == "analysis":
            p=db.project(o["id"])
            c=next((c for c in p["clips"] if c["id"]==o.get("clip")),None)
            return media.clip_analysis(p,c)
        if op == "draft":
            db.save("draft", o["clip"]["id"], o["clip"])
            return True
        if op=="new-sequence":
            import timeline
            with db.LOCK:
                p=db.project(o["project"])
                c=dict(id=uuid.uuid4().hex[:12],batch=p.get("batch",0),start=0,end=p["duration"],reason="Manual sequence",hook=p["title"],quote="",score=0,focus=50,ranking=dict(provider="Manual"),frame="Fit",preset="Reaction",normalize=False,revision=1,codec="H.264",history=[])
                data=media.clip_analysis(p,c)
                for k in ("segments","energy","points"):data.setdefault(k,[])
                timeline.create(p,c,data,dict(layout="Reaction"))
                c.update(aspect="16:9" if p["width"]>p["height"] else "9:16" if p["height"]>p["width"] else "1:1")
                c["timeline"].update(title=False,composition="Full source",cameraOn=False,fx=[],cues=[],graphics=[],markers=[],canvasMode="Fill",overlayStyle="None")
                p["clips"].insert(0,c)
                db.update(p)
                return {"id":c["id"]}
        if op=="sounds":return db.load(db.APP/"Sounds/index.json",[])
        if op=="improve":
            import director
            p=db.project(o["project"]); c=validate(o["clip"],p)
            return director.improve(p,c,media.clip_analysis(p,c))
        if op == "clip":
            p = db.project(o["project"])
            clip = next(c for c in p["clips"] if c["id"] == o["id"])
            draft = db.get("draft", clip["id"])
            if o.get("restore") and draft and draft.get("revision") == clip["revision"]:
                return dict(draft, recovered=True, history=clip.get("history", []))
            return clip
        if op == "edit":
            with db.LOCK:
                p = db.project(o["project"])
                c = validate(o["clip"], p)
                old = next(x for x in p["clips"] if x["id"] == c["id"])
                c.pop("recovered", None)
                hist = old.get("history", [])
                if o.get("variant"):
                    c.update(id=uuid.uuid4().hex[:12], revision=1, history=[])
                    p["clips"].insert(0, c)
                else:
                    old.pop("history", None)
                    c.update(
                        history=(hist + [dict(old)])[-25:], revision=old["revision"] + 1
                    )
                    old.update(c)
                db.update(p)
                if not o.get("variant"):
                    db.save("draft", c["id"], {})
                return dict(id=c["id"], revision=c["revision"])
        if op == "mark":
            with db.LOCK:
                p = db.project(o["id"])
                p.update({k: o[k] for k in ["favorite", "collection"] if k in o})
                db.update(p)
            return True
        if op == "prefs":
            current = db.prefs()
            current.update(o)
            if current.get("mode") in ("Custom", "Auto") and current.get("assistant"):
                a = db.cleanpath(current["assistant"])
                current["volume"] = db.volume(a)
                if (
                    float(current.get("reserve", 0)) < 0
                    or not 0.01 <= float(current.get("cap", 0)) <= 1024
                ):
                    raise ValueError("Set a valid cap and reserve.")
            return db.save("prefs", "user", current)
        if op == "storage":
            if o.get("clear"):
                db.cleanup(db.ROOT / "Cache")
            a = db.scratch_area(db.prefs())
            if o.get("clear") and a:
                db.cleanup(a)
            return dict(
                usage={
                    d: db.size(db.ROOT / d)
                    for d in ["Library", "Cache", "Models", "Exports", "Backups"]
                },
                scratch=db.size(a) if a else 0,
                reclaim=sum(
                    db.size(t)
                    for d in [db.ROOT / "Cache", a]
                    for t in db.owned(d)
                    if t not in db.active
                ),
            )
        if op=="desktop-sheet":
            import director
            p=db.project(o["project"]);c=validate(o["clip"],p)
            if c.get("timeline",{}).get("sourceId",p["id"])!=p["id"]:raise ValueError("Check the source clip.")
            cuts=c.get("timeline",{}).get("cuts") or [dict(start=c["start"],end=c["end"])]
            lengths=[float(x["end"])-float(x["start"]) for x in cuts]
            if any(v<=0 for v in lengths):raise ValueError("Check the cut times.")
            locations=[]
            for j in range(9):
                pos=(j+.5)*sum(lengths)/9
                for seg,n in zip(cuts,lengths):
                    if pos<n:
                        at=float(seg["start"])+pos
                        if not c["start"]<=at<=c["end"]:raise ValueError("Check the selected interval.")
                        locations.append(dict(at=round(at,2),id=j+1));break
                    pos-=n
            folder=db.folder(p)/"Contact Sheets"
            folder.mkdir(exist_ok=True)
            i=uuid.uuid4().hex[:12];path=folder/("Fuzzle-Shots-"+i+".jpg")
            t=c.get("timeline") or {}
            crop=director.region([t.get("game"+k) for k in "XYWH"]) if t.get("composition")=="Corner camera" and o.get("screenOnly") else None
            if o.get("screenOnly") and not crop:raise ValueError("Set the screen crop on Canvas first.")
            stamps=director.sheet(p["path"],locations,path,lambda:None,crop)
            db.save("sheet",i,dict(path=str(path),project=p["id"]))
            return dict(id=i,path=str(path),stamps=stamps)
        if op=="desktop-send":return assistance.send_brief(o)
        if op=="desktop-list":return assistance.desktop_session()
        if op=="desktop-note":return assistance.desktop_session(o["session"])
        if op == "models":
            return [x for x in providers.inventory() if x["name"]!=providers.MAG] if db.prefs().get("profile") == "Offline" else ai.models()
        if op == "runtime-stop":
            if busy:raise ValueError("Finish the active job before unloading.")
            providers.close()
            return True
        if op == "runtime-log":
            log=db.ROOT/"Reports/inference.log"
            if not log.exists():return "No runtime events yet."
            with log.open("rb") as r:
                r.seek(max(0,log.stat().st_size-3500))
                return r.read().decode("utf8","replace")
        if op == "catalog":
            return providers.catalog()
        if op == "remove":
            if busy:
                raise ValueError("Wait for active work to finish.")
            providers.remove(o["name"])
            return True
        if op == "rescan":
            drives = []
            threading.Thread(target=refresh, daemon=True).start()
            return ai.pc()
        if op == "voice":
            return voice(o)
        if op == "legacy":
            webbrowser.open("http://localhost:3107/workstation")
            return True
        if op == "open":
            path = db.ROOT
            if o.get("project"):
                path = Path(db.project(o["project"])["path"]).parent
            if o.get("export"):
                path = Path(db.get("export", o["export"])["path"]).parent
            if o.get("folder") in [
                "B-roll",
                "Library",
                "Exports",
                "Reports",
                "Backups",
                "Models",
                "Cache",
            ]:
                path = db.ROOT / o["folder"]
                if o["folder"] == "B-roll":path.mkdir(exist_ok=True)
            if not path.is_dir():
                raise ValueError("Folder unavailable")
            os.startfile(path)
            return True
        if op == "shutdown":
            stop.set()
            server.should_exit = True
            return True
        raise ValueError("Unknown command")
    except Exception as e:
        return JSONResponse(
            {"error": str(e)[:240] or "Unable to finish. Try again."}, 400
        )


def refresh():
    global machine
    machine = ai.pc()


if __name__ == "__main__":
    app.mount("/", StaticFiles(directory=db.APP / "web", html=True), name="studio")
    server = uvicorn.Server(
        uvicorn.Config(
            app, host="127.0.0.1", port=port, access_log=False, log_level="error"
        )
    )
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=hardware, daemon=True).start()
    server.run()
    stop.set()
    providers.close()
