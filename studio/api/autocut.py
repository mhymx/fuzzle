"""Auto Edit options applied to editable source-time Fuzzle timelines."""
from pathlib import Path
from types import SimpleNamespace
import storage as db
import timeline
from supo import broll, cleanup, clip_cleanup
from supo.action import action_stretches

STYLES = {
    "Default": ("Impact", 100, "Pop", "FFFFFF", "47DDFF"),
    "Hormozi": ("Arial Black", 103, "Pop", "FFFFFF", "63FF47"),
    "MrBeast": ("Impact", 122, "Bounce", "36F6FF", "4848FF"),
    "Minimal": ("Segoe UI", 79, "Fade", "FFFFFF", "FFFFFF"),
    "TikTok": ("Arial Black", 98, "Pop", "FFFFFF", "A734FF"),
    "Neon": ("Bahnschrift", 107, "Spring", "FFFF58", "FF41FF"),
    "Podcast": ("Verdana", 89, "Fade", "FFFFFF", "FFE099"),
}


def settings(opt, duration):
    # Preset targets are before optional silence removal.
    mode = opt.get("durationMode")
    ranges = {"Short":(15,30), "Medium":(30,60), "Long":(60,120)}
    if opt.get("spread") and opt.get("layout")=="Director" and opt.get("framing","As edited")=="As edited":
        opt["batchAutoFrame"]=True
    if mode in ranges:
        low, high = ranges[mode]
        opt.update(length=(low+high)//2, limits=(low,high))
    elif mode == "Auto":
        opt["length"] = max(8,min(60,round(duration**.5*2.8)))
    if opt.get("pauseCut") or opt.get("fillerCut") or mode in ranges:
        opt["tighten"] = False


def clean(c, data, opt):
    t = c["timeline"]
    opts = clip_cleanup.normalize_clip_cleanup_settings(opt.get("pauseCut"), opt.get("pauseMs"),
        opt.get("fillerCut"), (opt.get("phrases") or "").split(",") if opt.get("fillerCut") else [])
    if not clip_cleanup.clip_cleanup_enabled(opts):
        return
    points = data["points"]
    step = points[1]["at"] - points[0]["at"] if len(points)>1 else 1
    activity = []
    if points:
        activity = [(a+points[0]["at"],b+points[0]["at"]) for a,b in
                    action_stretches([pt["delta"] for pt in points], max(.1,step))]
    energy = data["energy"]
    loud = max(.02,max(energy,default=0)*.65)
    activity += [(i/4,i/4+.25) for i in range(int(c["start"]*4),min(len(energy),int(c["end"]*4))) if energy[i]>loud]
    transcript = dict(words=[dict(text=w["word"],start=w["start"],end=w["end"]) for w in c["words"]],
                      activity=activity, language_code=data.get("language") or "en")
    cuts = [dict(row,start=a,end=b) for row in t["cuts"] for a,b in
            cleanup.build_clip_keep_ranges(transcript,row["start"],row["end"],opts) if b-a>=.08]
    if len(cuts)>20:
        c["reason"] += " · Cleanup exceeds 20 cuts. Use a shorter range."
    elif cuts:
        t["cuts"] = cuts
        t["cleanup"] = opts


def framing(c, p, data, frame):
    t = c["timeline"]
    points = [v for v in data["points"] if c["start"]<=v["at"]<c["end"] and v.get("faces")]
    if frame == "Auto 9:16":
        frame = "Speaker pan" if points else "Full frame 9:16"
    if frame == "As edited":
        return
    c["aspect"] = "Original" if frame=="Original" else "9:16"
    t.update(composition="Full source", cameraOn=False, canvasMode="Fill",zoom=1)
    if frame == "Split-screen":
        t.update(layout="Interview", composition="Side by side", canvasMode="Layout", panel=50)
    elif frame == "Full frame 9:16":
        t.update(layout="Reaction",canvasMode="Layout",fullFrame=True)
    elif frame == "Speaker pan":
        keys = []
        for sample in points:
            # Prefer a diarized side when available, otherwise the dominant detected face.
            side = next((x.get("speaker") for x in c["words"] if x["start"]<=sample["at"]<x["end"]),None)
            faces = sample["faces"]
            x = min(faces) if side=="Left" else max(faces) if side=="Right" else faces[0]
            visible = min(.999,p["height"]*9/(16*p["width"]))
            pos = round(100*max(0,min(1,(x-visible/2)/(1-visible))))
            if not keys or abs(pos-keys[-1]["x"])>10:
                if keys:
                    keys.append(dict(at=sample["at"]-.33,x=keys[-1]["x"]))
                keys.append(dict(at=sample["at"],x=pos))
        if keys:
            t["keys"] = keys if len(keys)<=15 else [keys[round(i*(len(keys)-1)/14)] for i in range(15)]
        else:
            c["reason"] += " · No faces found. Centered the picture."


def source_time(spans, at):
    for s in spans:
        if s["offset"]<=at<s["offset"]+s["secs"]:
            delta = (at-s["offset"])*s["r"]
            return s["b"]-delta if s["rev"] else s["a"]+delta
    return None


def cutaways(p, c, data, check):
    from media import EXT, probe
    t = c["timeline"]
    spans,total = timeline.plan(c,float(timeline.fps(p)))
    words = [dict(start=at,text=w["word"]) for w in c["words"]
             if (at:=timeline.outtime(spans,w["start"])) is not None]
    words.sort(key=lambda item:item["start"])
    folder = db.ROOT/"B-roll"
    c["autoRoll"] = "No match. Add keyword-named videos to the footage folder."
    if total<5.5 or not words:
        c["autoRoll"] = "Needs spoken words and at least 5.5 seconds."
        return
    options = []
    if folder.is_dir():
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() in EXT and f.is_file() and f.resolve()!=Path(p["path"]).resolve():
                options.append((f,0,dict(title=f.stem.replace("_"," "))))
    # Only borrow non-face material outside the selection with related dialogue.
    # Scan ordered descriptions once per clip, even on long recordings.
    segments = data["segments"]
    cursor = 0
    for pt in data["points"]:
        a = pt["at"]
        if pt["faces"] or pt["delta"]<2 or a+3>p["duration"] or not (a+3<c["start"] or a>c["end"]):
            continue
        while cursor<len(segments) and segments[cursor]["end"]<=a-1:
            cursor+=1
        nearby=[]
        for i in range(cursor,len(segments)):
            if segments[i]["start"]>=a+3:break
            nearby.append(segments[i]["text"])
        if nearby:
            options.append((Path(p["path"]),a,dict(title=" ".join(nearby))))
    stop = set("that this there with have were from they what when where about because these just like almost would came their them going then told into know more look one every other didn been said".split())
    matches = []
    eligible=[(i,w,broll._content_words(w["text"])-stop) for i,w in enumerate(words) if 2.9<=w["start"]<=total-2.4]
    for j, (path,offset,desc) in enumerate(options):
        if j%25==0:
            check()
        terms = broll._content_words(desc["title"])-stop
        for i,w,keys in eligible:
            if not any(len(k)>=3 and broll._same_word(k,d) for k in keys for d in terms):
                continue
            context = broll.cue_context(words,w["start"],2.6)
            query = " ".join(x["text"] for x in words[max(0,i-2):i+4])
            if broll.footage_mismatch(desc,query,context):
                continue
            priority = broll.footage_relevance(desc,query) + (4 if path!=Path(p["path"]) else 0)
            matches.append((-priority,w["start"],j))
    accepted, used = [],set()
    count = min(6-len(t["overlays"]), broll.max_cues_for_duration(total))
    for _,at,j in sorted(matches):
        if len(accepted)>=count:
            break
        path,offset,desc = options[j]
        if path in used or any(abs(at-item["start"])<5 for item in accepted):
            continue
        check()
        try:
            available = p["duration"]-offset if path==Path(p["path"]) else probe(path)["duration"]
        except (OSError,ValueError,RuntimeError):
            used.add(path)
            continue
        if available<1.55:
            continue
        suggested = SimpleNamespace(start=at,duration=min(2.6,available-.05),query=desc["title"])
        cues = broll.select_cues([suggested],words,total,1)
        if cues and sum(x["duration"] for x in accepted)+cues[0]["duration"]<=total*broll.MAX_COVERAGE:
            cue = cues[0]
            start = source_time(spans,cue["start"])
            if start is None:
                continue
            t["overlays"].append(dict(autoRoll=True,path=str(path),offset=offset,at=start,
                duration=cue["duration"],fill=True,width=100,x=0,y=0,audio="Mute",gain=0,opacity=100))
            accepted.append(cue)
            used.add(path)
    if accepted:
        c["autoRoll"] = "Editable in Layers"


def apply(p,c,data,opt,check):
    frame = opt.get("framing","As edited")
    caption = opt.get("captionLook","As edited")
    if opt.get("batchAutoFrame") and not c.get("timeline"):
        frame = "Auto 9:16"
    if frame=="As edited" and caption=="As edited" and not any(opt.get(k) for k in ("autoRoll","pauseCut","fillerCut")):
        return
    if not c.get("timeline"):
        aspect = c["aspect"]
        timeline.create(p,c,data,dict(layout="Reaction"))
        c["timeline"].update(cameraOn=False,composition="Full source",cues=[],canvasMode="Fill",titleSeconds=3)
        c["aspect"] = aspect
        if frame=="As edited" and aspect=="9:16":
            frame="Full frame 9:16"
    t = c["timeline"]
    framing(c,p,data,frame)
    if caption in STYLES:
        font,size,motion,base,active = STYLES[caption]
        if caption not in ("Minimal","Podcast"):
            t.update(headlineStyle="Spotlight",headlineY=18,headlineSize=102,
                     accent={"Hormozi":"Lime","MrBeast":"Gold","Neon":"Cyan"}.get(caption,"White"))
        t.update(captionsOn=True,captionLook=caption,captionFont=font,captionSize=size,motion=motion,
                 captionBase=base,captionActive=active,captionY=81,title=True,titleSeconds=3)
    elif caption=="Off":
        t["captionsOn"]=False
    clean(c,data,opt)
    if opt.get("autoRoll"):
        cutaways(p,c,data,check)
