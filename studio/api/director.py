"""Local decisions for the editable reaction and interview tracks."""
from pathlib import Path
import math,re
import storage as db


def samples(path,times,check=lambda:None):
    import cv2
    capture=cv2.VideoCapture(str(path))
    try:
        for at in times:
            check()
            capture.set(cv2.CAP_PROP_POS_MSEC,max(0,at)*1000)
            ok,im=capture.read()
            if ok:yield at,im
    finally:capture.release()


def sheet(path,locations,dest,check,crop=None):
    import cv2,numpy as np
    rows=math.ceil(len(locations)/3)
    out=np.full((rows*248,1152,3),24,np.uint8)
    stamps=[]
    for i,(at,frame) in enumerate(samples(path,[r["at"] for r in locations],check)):
        loc=next(r for r in locations if r['at']==at)
        x=i%3*384;y=i//3*248
        h,w=frame.shape[:2]
        if crop:
            cx,cy,cw,ch=crop
            frame=frame[int(h*cy/100):int(h*(cy+ch)/100),int(w*cx/100):int(w*(cx+cw)/100)]
            h,w=frame.shape[:2]
        scale=min(380/w,214/h)
        w,h=round(w*scale),round(h*scale)
        x0=x+(384-w)//2;y0=y+(216-h)//2
        out[y0:y0+h,x0:x0+w]=cv2.resize(frame,(w,h),interpolation=cv2.INTER_AREA)
        cv2.putText(out,"ID %d    %.2f s"%(loc["id"],at),(x+10,y+237),cv2.FONT_HERSHEY_SIMPLEX,.56,(201,249,217),1,cv2.LINE_AA)
        stamps.append(loc)
    if not stamps:raise ValueError("No sampled frames. Try a local proxy or use text only.")
    dest.write_bytes(cv2.imencode('.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,87])[1].tobytes())
    return stamps


def region(value):
    if not isinstance(value,list) or len(value)!=4:return
    if not all(type(x) in (float,int) and math.isfinite(x) for x in value):return
    x,y,w,h=value
    if min(x,y)>=0 and min(w,h)>=10 and x+w<=100.1 and y+h<=100.1:
        return [round(v,2) for v in value]


def vision(ans,c,stamps):
    """Reject out-of-bounds geometry, off-timeline edits and arbitrary overlay text."""
    start,end=c["start"],c["end"]
    out={"sampled":stamps,"events":[]}
    for k in ("camera","screen"):
        r=region(ans.get(k))
        if r and (k!="camera" or r[2]*r[3]<4900) and (k!="screen" or r[2]*r[3]>1800):out[k]=r
    for event in (ans.get("events") or [])[:5] if isinstance(ans.get("events"),list) else []:
        if not isinstance(event,dict):continue
        at=event.get("at");kind=event.get("kind")
        if type(at) not in (float,int) or not start<=at<end or kind not in ("Punch","Tag","Cut","Hold"):continue
        item=dict(at=round(at,3),kind=kind)
        if event.get("sound") in ("Impact","Whoosh","Pop","None"):item["sound"]=event["sound"]
        out["events"].append(item)
    return out


def detect(p,a,b,check):
    """Find persistent screen edges and a corner camera in several native frames."""
    import cv2,numpy as np
    if p["width"]/p["height"]<1.35:return {}
    frames=[cv2.resize(im,(640,360),interpolation=cv2.INTER_AREA) for _,im in samples(p["path"],[a+(b-a)*x for x in (.07,.24,.43,.66,.89)],check)]
    if len(frames)<3:return {}
    stack=np.array(frames,dtype=np.float32)
    face=cv2.CascadeClassifier(str(db.APP/"Models/face.xml"))
    faces=[]
    for frame in frames:
        for x,y,w,h in face.detectMultiScale(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),1.12,4,minSize=(24,24)):
            faces.append(((x+w*.5)/640,(y+h*.5)/360,w/640))
    votes=[f for f in faces if min(f[0],1-f[0])<.30 and f[2]<.23]
    right=bool(votes and np.median([f[0] for f in votes])>.5)
    bottom=bool(votes and np.median([f[1] for f in votes])>.5)
    if right:stack=stack[:,:,::-1]
    if bottom:stack=stack[:,::-1]
    def edge(v,low,high):
        i=int(low*len(v));j=int(high*len(v))
        k=i+int(v[i:j].argmax())
        return (k+1)/len(v),float(v[k])
    def seam(cube,axis):
        diff=np.abs(np.diff(cube,axis=axis)).mean(axis=3)
        return np.percentile(diff,35,axis=0).mean(axis=0 if axis==2 else 1)
    x,sx=edge(seam(stack[:,:75],2),.155,.39)
    y,sy=edge(seam(stack[:,:,:max(80,int(x*640)-6)],1),.16,.53)
    if (sx<17 or sy<15) and len(votes)<2:return {}
    if sx<11 or sy<10:return {}
    x=round(100*x,1);y=round(100*y,1)
    camera=[100-x if right else 0,100-y if bottom else 0,x,y]
    move=np.std(stack,axis=0).mean(axis=2)
    def extent(signal):
        smooth=np.convolve(signal,np.ones(5)/5,mode="same")
        good=np.where(smooth>max(5,np.percentile(smooth,75)*.32))[0]
        if len(good)<len(signal)*.42:return (0,100)
        return round(good[0]*100/len(signal),1),round((good[-1]+1)*100/len(signal),1)
    top,last=extent(move[:,260:480].mean(axis=1))
    first,end=extent(move[158:288,:].mean(axis=0))
    if top<5:top=0
    if last>96:last=100
    if end>96:end=100
    if top>10 and last<96 and end-x>40:
        first=max(x+min(4,x*.135),first)
        x=first;camera[2]=x
        if right:camera[0]=100-x
    elif len(votes)<2:return {}
    else:first=0
    screen=[100-end if right else first,100-last if bottom else top,end-first,last-top]
    return dict(camera=region(camera),screen=region(list(map(float,screen))),faces=len(votes))


def compact(c,words,target,rate,data):
    a,b=c["start"],c["end"]
    if not words or target<5 or b-a<=target+.04:return [(a,b)]
    remove=b-a-target
    gaps=[]
    for left,right in zip(words,words[1:]):
        lo=max(a,left['end']+.32)
        hi=min(b,right['start']-.22)
        if hi-lo<.65:continue
        if any(lo<=at<=hi for at in c.get("protectedBeats",[])):continue
        # Keep an extra beat before an audible reaction.
        if re.search(r"^(what|wow|wait|oh|holy|grabe|hala)\b",right["word"],re.I):hi-=.35
        if hi-lo>.4:gaps.append((lo,hi))
    if words[0]["start"]-a>1:gaps.append((a,words[0]["start"]-.3))
    if b-words[-1]["end"]>1:gaps.append((words[-1]["end"]+.48,b))
    gaps.sort(key=lambda r:r[0]-r[1])
    removed=[]
    for lo,hi in gaps[:14]:
        if remove<=.01:break
        amount=min(remove,hi-lo)
        if lo==a:x=a
        elif hi==b:x=b-amount
        else:x=(lo+hi-amount)*.5
        removed.append((x,x+amount));remove-=amount
    parts=[];at=a
    for lo,hi in sorted(removed):
        if lo-at>.06:parts.append((at,lo))
        at=hi
    if b-at>.06:parts.append((at,b))
    return parts or [(a,b)]


def polish(p,c,data,opt,check=lambda:None):
    t=c["timeline"];a,b=c["start"],c["end"];hint=c.get("ranking",{})
    words=c.get("words",[])
    reaction=t["layout"]=="Reaction"
    t.update(captionFont="Impact",captionSize=138 if reaction else 118,outline=7,accent="Cyan",
          headlineSize=108,headlineStyle="Spotlight" if reaction else "Paper",soundMix="Punchy" if reaction else "Soft",headlineY=20 if reaction else 33,captionY=80 if reaction else 56,
          mask="Circle",camera=33,cameraX=4,cameraY=68,cameraOn=True,blur=15,style="Vivid",intensity=16,
          motion="Bounce",intro=0,outro=.12,fx=[],cues=[],finish="Spotlight")
    sight=hint.get("vision") or {}
    if reaction and not opt.get("keepFrame"):
        local={}
        if not sight.get("camera") or not sight.get("screen"):
            try:local=detect(p,a,b,check)
            except (RuntimeError,ValueError,OSError):pass
        cam=sight.get("camera") or local.get("camera");bg=sight.get("screen") or local.get("screen")
        if cam:
            t.update(composition="Corner camera",cropSource=hint.get("model","Provider")+" · vision" if sight.get("camera") else "Local frame analysis")
            for key,box in [("cam",cam),("game",bg or [0,0,100,100])]:
                for k,v in zip("XYWH",box):t[key+k]=v
        elif p["width"]<p["height"]*1.35 or not any(pt.get("faces") for pt in data["points"] if a<=pt["at"]<b):
            t.update(composition="Full source",cameraOn=False,cropSource="No reliable camera region")
    from timeline import fps
    rate=float(fps(p))
    if abs(rate-24)<.04:rate=24;t["outputRate"]="24 fps"
    target=float(max(8,min(150,int(opt.get("length",60)))))
    if opt.get("tighten") and b-a>target:
        lock=[e["at"] for e in sight.get("events",[]) if e.get("kind") in ("Hold","Punch","Tag")]
        parts=compact(dict(c,protectedBeats=lock),words,target,rate,data)
        duration=sum(hi-lo for lo,hi in parts)
        ratio=duration/target
        speed=ratio if 1<=ratio<=1.14 else 1.
        rows=[dict(start=lo,end=hi,rate=speed,endRate=speed,reverse=False,hold=0,transition="Cut",fade=.08) for lo,hi in parts]
        if speed==ratio:
            frames=round(target*rate)-sum(round((r["end"]-r["start"])*rate/speed) for r in rows[:-1])
            if frames>0:rows[-1].update(rate=(rows[-1]["end"]-rows[-1]["start"])*rate/frames,endRate=(rows[-1]["end"]-rows[-1]["start"])*rate/frames)
        t["cuts"]=rows
    def inside(at):return any(seg["start"]<=at<seg["end"] for seg in t["cuts"])
    events=sight.get("events",[])
    markers=[e["at"] for e in events if inside(e["at"])]
    # Split only in gaps. Keep both pieces so the original dialogue remains intact.
    for e in events:
        if e["kind"]!="Cut" or len(t["cuts"])>=18:continue
        m=e["at"]
        if any(w["start"]-.04<m<w["end"]+.04 for w in words):continue
        for i,r in enumerate(t["cuts"]):
            if r["start"]+.55<m<r["end"]-.55:
                t["cuts"][i:i+1]=[dict(r,end=m),dict(r,start=m)]
                break
    def importance(w):
        at=w["start"];e=data.get("energy",[])
        level=max(e[max(0,int(4*at)-1):int(4*at)+3],default=0)
        term=re.sub("[^A-Za-z]","",w["word"]).lower()
        emph=term in "what wow wait oh holy insane crazy never actually stop look finally perfect first how why no grabe hala bakit".split()
        return level*6+.6*emph+.4*bool(re.search("[!?]",w["word"]))+.14*min(1,len(term)/6)
    good=[w for w in words if inside(w["start"]) and w["start"]<b-.4]
    peaks=[(e["at"],e["kind"]) for e in events if e["kind"] in ("Punch","Tag") and inside(e["at"])]
    if hint.get("peak") and inside(hint["peak"]):peaks.append((hint["peak"],"Punch"))
    peaks.extend((w["start"],"Auto") for w in sorted(good,key=importance,reverse=True) if importance(w)>.55)
    limit=min(5,max(1,round((b-a)/14))) if reaction else min(2,round((b-a)/25))
    protected=[e["at"] for e in events if e["kind"]=="Hold"]
    picked=[]
    for at,kind in peaks:
        if len(picked)>=limit:break
        if at<a+.6 or any(abs(x-at)<6 for x in picked) or any(abs(x-at)<1.3 for x in protected):continue
        if not good:break
        nearest=min(good,key=lambda w:abs(w["start"]-at))
        text=nearest["word"].strip(" .,").upper()[:20]
        if len(text)<2:continue
        if kind=="Auto" and text.strip("!?").lower() in ("the","they","that","what","a","and","to","this","i","it","in") and not text.endswith(("!","?")):kind="Punch"
        if kind=="Auto":kind="Tag" if len(picked)%2 and len(text)>3 else "Punch"
        hit=round(at,3)
        t["fx"].append(dict(at=hit,kind=kind,text=text,duration=.56 if kind=="Punch" else .82))
        cue=next((e["sound"] for e in events if e["at"]==at and "sound" in e),("Whoosh" if len(picked)==2 else "Impact") if kind=="Punch" else "Pop")
        if cue=="None":picked.append(hit);continue
        t["cues"].append(dict(at=hit,kind=cue,gain=-22 if reaction else -29,fade=.16,duration=.29,mute=False))
        picked.append(hit)
    t["markers"]=sorted(set(markers+picked+t["markers"]))
    if reaction and good and hint.get("provider")=="Signals":
        phrases=[];chunk=[]
        for w in good:
            if chunk and (w["start"]-chunk[-1]["end"]>.9 or len(chunk)>=9):
                phrases.append(chunk);chunk=[]
            chunk.append(w)
            if re.search(r"[.!?]$",w["word"]):phrases.append(chunk);chunk=[]
        if chunk:phrases.append(chunk)
        lines=[x for x in phrases if 4<=len(x)<=9 and all(w.get("probability",1)>.18 for w in x)]
        reflections=[s for s in data["segments"] if a<=s["start"]<b and re.search(r"^(i['’]m|i|we|this|that|it) (actually|finally|never|really|didn['’]t|can['’]t|just|thought|had|was|could)",s["text"].strip(),re.I)]
        if reflections:
            phrase=reflections[-1]["text"].strip().split()
            for i,word in enumerate(phrase[4:],4):
                if word.lower() in ("a","an","but","and","or") or re.search(r"[.!?]$",phrase[i-1]):phrase=phrase[:i];break
            c["hook"]=" ".join(phrase[:9])
        elif lines:
            best=max(lines,key=lambda x:sum(importance(w) for w in x)/math.sqrt(len(x))+0.5*bool(re.search(r"[?!]$",x[-1]["word"])))
            c["hook"]=" ".join(w["word"] for w in best)
    c["reason"]="Editable local cut · %d shots · %d accents"%(len(t["cuts"]),len(t["fx"]))


def arcs(data,p,length):
    # Work backwards from a sentence ending. Budget room for removing mid-story waits.
    from intelligence import pool
    segments=data['segments']
    if not segments:return []
    proposal=[]
    for n,seg in enumerate(segments):
        end=min(p['duration'],seg['end']+.24)
        if end<length:continue
        for first in reversed(segments[:n]):
            start=max(0,first['start']-.25)
            if end-start>length*1.34:break
            if end-start<length:continue
            words=[w for row in segments if start<=row['start']<end for w in row['words']]
            if len(words)<length*.85:continue
            gaps=sum(max(0,y["start"]-x["end"]-.58) for x,y in zip(words,words[1:]) if y["start"]-x["end"]>1.18)
            if end-start-gaps>length*1.13:continue
            text=" ".join(w["word"] for w in words)
            proposal.append(dict(start=start,end=end,quote=text,hook=" ".join(text.split()[:7]),focus=50,action=.65,score=83,reason="A complete exchange with room to tighten pauses"))
    return proposal


def momentum(c):
    text=c["quote"].lower()
    surprise=re.findall(r"\b(?:holy|wow|crazy|insane|unbelievable|wild|surprise|unexpected|what|wait|never|amazing|grabe|hala)\b",text)
    payoff=re.findall(r"\b(?:actually|finally|realized|turns out|ended up|after all|now i|didn't know|i thought|it worked|pala)\b",text[-195:])
    return 3*min(6,len(set(surprise)))+4*min(3,len(set(payoff)))+6*bool(payoff and surprise)-4*bool(re.match(r"^(and|uh|so|he|they) ",text))

def improve(p,c,data):
    """A local, undoable finish pass. Protect the cut list and any user tracks."""
    import copy,timeline
    if not data.get("segments") and not c.get("words"):raise ValueError("Run Auto clip to transcribe the source first.")
    for key in ["points","energy","segments"]:data.setdefault(key,[])
    old=copy.deepcopy(c.get("timeline") or {})
    hook=c.get("hook","")
    if not old:
        words=c.get("words")
        timeline.create(p,c,data,dict(layout="Reaction"))
        if words:c["words"]=words
    polish(p,c,data,{"keepFrame":bool(old)})
    if hook.strip():c["hook"]=hook
    t=c["timeline"]
    for k in ("composition","camX","camY","camW","camH","gameX","gameY","gameW","gameH","camera","cameraOn","cameraX","cameraY","mask","cuts","outputRate","keys","split","side","panel","overlays","cropSource","blur"):
        if k in old:t[k]=old[k]
    return finish_sequence(c,old)

def finish_sequence(c,old):
    t=c["timeline"]
    reaction=t["layout"]=="Reaction"
    t["title"]=True
    t["music"]=old.get("music",dict(asset="bed04" if reaction else "bed03",gain=-13 if reaction else -18,duck=True))
    t.setdefault("tagMotion","Stamp")
    t.setdefault("overlayStyle","None")
    keep=[x for x in old.get("cues",[]) if not x.get("generated")]
    marks=[x for x in old.get("fx",[]) if not x.get("generated")]
    def unique(seq,x):return not any(abs(v["at"]-x["at"])<.36 for v in seq)
    for x in t["fx"]:
        if len(marks)<16 and unique(marks,x):marks.append(dict(x,generated=True))
    for x in t["cues"]:
        if len(keep)<32 and unique(keep,x):
            if reaction and x["kind"]=="Impact":x.update(asset="fx08",kind="Bass drop",duration=.87,gain=-21)
            if reaction and x["kind"]=="Whoosh":x.update(asset="fx06",kind="Air sweep",duration=.84,gain=-21)
            keep.append(dict(x,generated=True))
    if reaction:
        for i,row in enumerate(t["cuts"][1:]):
            if i%2 or row.get("transition","Cut") not in ("Cut","Smooth left","Dissolve"):continue
            row.update(transition="Smooth left" if i==0 else "Dissolve",fade=.17)
            if len(keep)<32 and unique(keep,row|dict(at=row["start"])):keep.append(dict(at=row["start"],kind="Switch" if i else "Shutter",asset="fx05" if i else "fx01",duration=.4,fade=.06,gain=-23,generated=True))
        for x in list(marks):
            if x["kind"]=="Punch" and len(marks)<16:
                marks.append(dict(at=x["at"],kind="Chromatic",duration=.13,generated=True))
                break
    graphics=[x for x in t.get("graphics",[]) if not x.get("generated")]
    if reaction and t.get("cameraOn") and t.get("mask")=="Circle" and len(graphics)<24:
        hit=next((m for m in marks if m["kind"]=="Punch"),None)
        if hit:
            import math
            size=t["camera"]
            graphics.append(dict(kind="Circle",generated=True,points=[dict(x=50+50*math.cos(i*math.pi/32),y=50+50*math.sin(i*math.pi/32)) for i in range(64)],at=hit["at"],duration=.63,x=t.get("cameraX",4)+size/2,y=t.get("cameraY",68),width=size+2,ratio=100,fill="#ffe360",stroke="#37eaff",hollow=True,alpha=92,angle=0,outline=5,animation="Pulse"))
    t.update(cues=keep,fx=marks,graphics=graphics)
    return c
