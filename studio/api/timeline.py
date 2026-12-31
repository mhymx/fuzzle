"""Fuzzle / OpenCut bridge v1. Source times in seconds, render endpoints snapped to frames."""
from fractions import Fraction
from pathlib import Path
import math,re,textwrap
def bound(n,a,b):
    v=float(n)
    if not math.isfinite(v):raise ValueError("Invalid timeline value.")
    return max(a,min(b,v))
def create(p,c,data,opt):
    layout=opt.get("layout","Standard")
    hint=c.get("ranking",{})
    if layout=="Director":layout=hint.get("layout","Standard")
    if layout not in ("Reaction","Interview"):return
    a,b=c["start"],c["end"]
    pts=[x["faces"][0] for x in data["points"] if a<=x["at"]<b and x.get("faces")]
    left=not pts or sum(pts)/len(pts)<.5
    peak=hint.get("peak")
    if peak is None:
        en=data["energy"];start=int((a+.54*(b-a))*4);end=min(len(en),int(b*4))
        peak=max(range(start,end),key=en.__getitem__)/4 if end>start else (a+b)/2
    words=[x.copy() for t in data["segments"] for x in t["words"] if a<=x["start"]<b]
    if layout=="Interview":
        for i,x in enumerate(words):
            if x["word"].endswith("?") and 4<=i<17:
                c["hook"]=" ".join(k["word"] for k in words[:i+1]);break
    marker=round(peak,3)
    cues=[]
    if layout=="Reaction" and peak>a+.75 and peak<b-.25:
        cues=[dict(at=marker,kind="Pop",gain=-19,fade=.08,duration=.25,mute=False)]
    c.update(aspect="9:16",cadence=True,words=words,timeline=dict(
        version=1,sourceId=p["id"],rate=p["rate"],originalDuration=p["duration"],proxy="proxy" if p.get("proxy") else "source",
        layout=layout,camX=0,camY=0,camW=23,camH=32,gameX=23,gameY=20,gameW=67,gameH=71,split=50,side="Left" if left else "Right",composition="Side by side" if p["width"]>=p["height"]*1.45 else "Full source",panel=46,camera=32,
        titleSeconds=3 if layout=="Interview" else 0,captionY=56 if layout=="Interview" else 79,captionSize=100,title=True,style="Natural",intensity=40,
        keys=[dict(at=a,x=50),dict(at=marker,x=50)],ease="Smooth",motion="Still",
        cuts=[dict(start=a,end=b,rate=1,endRate=1,reverse=False,hold=0,transition="Cut",fade=.14)],
        zoom=hint.get("zoom",1),markers=[marker],cues=cues,dialogue=0,overlays=[],mask="Square",intro=0,outro=0))
def fps(p):
    try:v=Fraction(p["rate"])
    except (ValueError,ZeroDivisionError):return Fraction(30)
    return v if 1<=v<=120 else Fraction(30)
def plan(c,rate):
    t=c["timeline"]
    if t.get("version")!=1:raise ValueError("Unsupported timeline revision.")
    if len(t["cuts"])>20:raise ValueError("Use up to 20 edits per sequence.")
    spans=[]
    cursor=0
    for row in t["cuts"]:
        a=max(c["start"],float(row["start"])); b=min(c["end"],float(row["end"]))
        if b-a<.5/rate:continue
        u,v=[bound(row.get(k,1),.5,2) for k in ("rate","endRate")]
        rev=bool(row.get("reverse"))
        if rev and b-a>8:raise ValueError("Split reversed footage into sections up to eight seconds.")
        n=min(6,max(1,math.floor((b-a)*2))) if abs(u-v)>.001 else 1
        for j in range(n):
            i=n-1-j if rev else j
            start=a+(b-a)*i/n;end=a+(b-a)*(i+1)/n
            f=(j+.5)/n
            if t.get("ease")=="Smooth":f=f*f*(3-2*f)
            r=u+(v-u)*f
            count=max(1,round((end-start)*rate/r))
            freeze=round(bound(row.get("hold",0),0,4)*rate) if j==n-1 else 0
            secs=count/rate
            fade=min(secs*.4,bound(row.get("fade",.12),0,1)) if j==0 and row.get("transition")=="Fade" else 0
            spans.append(dict(a=start,b=end,r=(end-start)/secs,rev=rev,offset=cursor/rate,frames=count+freeze,dur=(count+freeze)/rate,secs=secs,fade=fade,
                transition=row.get("transition","Cut") if j==0 else "Cut",
                blend=min(secs*.48,bound(row.get("fade",.17),0,1))))
            cursor+=count+freeze
    if not spans or len(spans)>42:raise ValueError("Check cut lengths and speed ramps.")
    return spans,cursor/rate
def outtime(spans,value):
    for x in spans:
        if x["a"]<=value<=x["b"]:
            return x["offset"]+((x["b"]-value) if x["rev"] else (value-x["a"]))/x["r"]
    return None
def motion(style):
    return {
        "Tilt":r"\frz-11\fscx86\fscy86\t(0,130,\frz0\fscx100\fscy100)",
        "Stretch":r"\fscx45\fscy118\t(0,112,\fscx100\fscy100)",
        "Flip":r"\fry76\t(0,138,\fry0)",
        "Roll":r"\frx-75\t(0,138,\frx0)",
        "Stamp":r"\fscx122\fscy122\blur4\t(0,115,\fscx100\fscy100\blur0)",
        "Focus":r"\blur10\t(0,155,\blur0)",
        "Spring":r"\fscy35\t(0,80,\fscy120)\t(80,150,\fscy100)",
        "Elastic":r"\fscx55\fscy55\t(0,60,\fscx115\fscy115)\t(60,112,\fscx90\fscy90)\t(112,168,\fscx100\fscy100)",
        "Drift":r"\frz5\fax-.25\t(0,180,\frz0\fax0)",
        "Blink":r"\fad(20,50)\fscy18\t(0,60,\fscy100)",
        "Bounce":r"\frz4\fad(45,95)\fscx60\fscy60\t(0,95,\fscx112\fscy112)\t(95,180,\fscx100\fscy100)"
    }.get(style,"")

def sound_path(o,group):
    if o.get("asset"):
        if not re.fullmatch(group+r"\d{2}",str(o["asset"])):raise ValueError("Choose an item from the sound library.")
        path=Path(__file__).resolve().parent.parent/"Sounds"/(o["asset"]+".mp3")
    else:path=Path(o.get("path",""))
    if not path.is_file() or path.suffix.lower() not in (".mp3",".wav",".flac",".m4a",".aac",".ogg",".mp4",".mov",".m4v",".mkv",".webm"):raise ValueError("Choose a local audio file or video with sound.")
    return path

TRANSITIONS={"Dissolve":"fade","Flash":"fadewhite","Slip left":"slideleft","Slip right":"slideright",
 "Wipe up":"wipeup","Wipe down":"wipedown","Push up":"slideup","Push down":"slidedown","Pixelate":"pixelize","Iris":"circleopen",
 "Zoom":"zoomin","Diagonal":"diagtl","Shutter":"horzopen","Curtain":"vertopen","Smooth left":"smoothleft","Smooth right":"smoothright",
 "Radial":"radial","Luma":"fadegrays","Squeeze":"squeezeh","Tiles":"hlslice","Diamond":"distance","Blur":"hblur","Noise":"dissolve"}

def graphics(t,w,h,spans,total):
    from media import stamp,escape
    def rgb(value):
        if not re.fullmatch(r"#[a-fA-F0-9]{6}",str(value)):return "FFFFFF"
        return value[5:7]+value[3:5]+value[1:3]
    rows=[]
    if len(t.get("graphics",[]))>24:raise ValueError("Use at most 24 graphic layers.")
    for j,v in enumerate(t.get("graphics",[])):
        start=outtime(spans,float(v.get("at",0)))
        if start is None or v.get("mute"):continue
        duration=min(total-start,bound(v["duration"],.08,180))
        if duration<.02:continue
        xx,yy=round(w*bound(v["x"],0,100)/100),round(h*bound(v["y"],0,100)/100)
        width=round(w*bound(v.get("width",25),2,100)/100)
        height=round(width*bound(v.get("ratio",100),10,250)/100)
        color=rgb(v["fill"]);stroke=rgb(v["stroke"])
        angle=-bound(v.get("angle",0),-180,180)
        alpha=round(255*(1-bound(v.get("alpha",100),0,100)/100))
        outline=bound(v.get("outline",4),0,22)*w/1080
        base=rf"\an5\shad0\bord{outline:.2f}\frz{angle}\1c&H{color}&\3c&H{stroke}&\alpha&H{alpha:02X}&"
        if v.get("hollow"):base+=r"\1a&HFF&"
        if v["kind"]=="Text":
            font=v.get("font")
            if font not in ("Arial Black","Impact","Segoe UI","Bahnschrift","Verdana"):font="Impact"
            text=escape(str(v.get("text","")))[:68]
            lines=textwrap.wrap(text,width=24)
            if not lines:continue
            size=round(min(w*.161,width*1.59/max(1,max(map(len,lines)))))
            body=rf"\fn{font}\fs{max(3,size)}"+"}"+r"\N".join(lines)
        else:
            pts=v.get("points",[])[:120]
            if len(pts)<3:continue
            pts=[(round(width*bound(p["x"],0,100)/100),round(height*bound(p["y"],0,100)/100)) for p in pts]
            ox=min(v[0] for v in pts);oy=min(v[1] for v in pts)
            coords=[f"{a-ox} {b-oy}" for a,b in pts]
            body=r"\p1}m "+coords[0]+" l "+" ".join(coords[1:]+[coords[0]])+r"{\p0}"
        mode=v.get("animation")
        loc=rf"\pos({xx},{yy})"
        anim=motion(mode)
        if mode=="Slide up":loc=rf"\move({xx},{yy+round(h*.09)},{xx},{yy},0,310)"
        if mode=="Slide left":loc=rf"\move({xx+round(w*.17)},{yy},{xx},{yy},0,300)"
        if mode=="Float":loc=rf"\move({xx},{yy},{xx},{yy-round(h*.065)})"
        if mode=="Spin":anim=rf"\frz{angle-180}\t(0,480,\frz{angle})"
        if mode=="Fade":anim=r"\fad(160,190)"
        if mode=="Pop":anim=r"\fscx12\fscy12\t(0,120,\fscx112\fscy112)\t(120,210,\fscx100\fscy100)"
        if mode=="Zoom":anim=rf"\fscx72\fscy72\t(0,{round(duration*1000)},\fscx115\fscy115)"
        if mode=="Pulse":anim="".join(rf"\t({i*320},{i*320+320},\fscx{n}\fscy{n})" for i in range(min(96,math.ceil(duration/.32))) for n in [100 if i%2 else 114])
        rows.append(f"Dialogue: {j+1},{stamp(start)},{stamp(start+duration)},Banner,,0,0,0,,{{"+loc+base+anim+body+"\n")
    return rows

def rotate(v):
    return {"90":"transpose=clock,","180":"hflip,vflip,","270":"transpose=cclock,"}.get(v,"")

def captions(c,words,w,h,spans,total,file):
    from media import stamp,escape
    t=c["timeline"];k=w/1080
    reaction=t["layout"]=="Reaction"
    fs=int(k*(85 if reaction else 82)*bound(t.get("captionSize",100),60,200)/100)
    font=t.get("captionFont","Impact")
    if font not in ("Arial Black","Impact","Segoe UI","Bahnschrift","Verdana"):font="Impact"
    bold=-1 if font in ("Segoe UI","Bahnschrift","Verdana") else 0
    stroke=bound(t.get("outline",6),1,14)*k
    accent={"Gold":"47DDFF","Lime":"64FFAC","Coral":"7680FF","White":"FFFFFF"}.get(t.get("accent"),"FFEA37")
    card=t.get("headlineStyle","Paper")
    bg,fg=("001A1510","00FFFFFF") if card=="Ink" else ("00"+accent,"00141110") if card=="Accent" else ("00FFFFFF","00141110")
    label=escape(c["hook"])[:106]
    lines=textwrap.wrap(label,width=29)[:4]
    title=int(k*(54 if len(lines)<4 else 46)*bound(t.get("headlineSize",100),65,172)/100)
    if "headlineSize" in t:
        lines=textwrap.wrap(label,width=max(13,int(w*1.73/max(1,title))))[:4]
        title=min(title,int(w*1.73/max([len(line) for line in lines]+[1])))
    info=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Words,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H000C0908,&HAA000000,{bold},0,0,0,100,100,0,0,1,{stroke},{2*k},5,0,0,0,1
Style: Banner,Impact,{title},&H00FFFFFF,&H00FFFFFF,&H0016130E,&H99000000,0,0,0,0,100,100,0,0,1,{5*k},{4*k},5,0,0,0,1
Style: Card,Segoe UI,{title},&H{fg},&H{fg},&H{bg},&H{bg},-1,0,0,0,100,100,0,0,3,{9*k},0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows=[]
    def add(a,b,style,y,body):
        if b-a>.008:rows.append(f"Dialogue: 0,{stamp(max(0,a))},{stamp(min(b,total))},{style},,0,0,0,,{{\\pos({w//2},{round(h*y)})}}{body}\n")
    if t.get("title",True):
        length=bound(t.get("titleSeconds",0),0,total) or total
        pos=.237 if reaction else min(.365,t["panel"]/100-.089)
        body=r"\N".join(lines)
        if "headlineY" in t:pos=bound(t["headlineY"],10,88)/100
        entry=r"{\fad(115,90)\fscx92\fscy92\t(0,160,\fscx100\fscy100)}" if t.get("motion")=="Bounce" else ""
        if card=="Spotlight":
            tokens=label.upper().split()
            if len(tokens)>2:
                div=min(range(1,len(tokens)),key=lambda j:abs(len(" ".join(tokens[:j]))-len(" ".join(tokens[j:]))))
                headlines=[" ".join(tokens[:div])," ".join(tokens[div:])]
            else:headlines=[" ".join(tokens)]
            block=max(1,max(map(len,headlines)))
            scale=min(116*k*bound(t.get("headlineSize",105),65,172)/115,w*1.48/block)
            for j,line in enumerate(headlines):
                size=round(scale*(1 if j==0 else 1.08))
                color="FFFFFF" if j==0 and len(headlines)>1 else accent
                y=pos+(j-(len(headlines)-1)*.5)*scale*.98/h
                anim=r"\fad(68,95)\fscx84\fscy84\t(0,112,\fscx104\fscy104)\t(112,204,\fscx100\fscy100)" if t.get("motion")!="Still" else ""
                add(j*.098,length,"Banner",y,r"{\fs"+str(size)+r"\c&H"+color+"&"+anim+"}"+line)
        else:add(0,length,"Card",pos,entry+body)
    for mark in t.get("fx",[])[:16]:
        if mark.get("kind")!="Tag" or mark.get("mute"):continue
        start=outtime(spans,float(mark["at"]))
        if start is None:continue
        text=escape(str(mark.get("text","")))[:22]
        if not text.strip():continue
        size=round(min(76*k,w*1.24/max(1,len(text))))
        label=r"{\fs"+str(size)+r"\1c&H0D120F&\3c&H"+accent+"&"+motion(mark.get("animation",t.get("tagMotion","Bounce")))+"}"+text
        add(start,start+bound(mark.get("duration",.72),.15,4),"Card",.296 if reaction else .726,label)
    groups=[]
    for x in spans:
        for word in sorted(words,key=lambda w:w["start"],reverse=x["rev"]):
            if not word["word"].strip():continue
            a=max(word["start"],x["a"]);b=min(word["end"],x["b"])
            if b<=a:continue
            start,end=sorted([outtime([x],a),outtime([x],b)])
            if groups and groups[-1][-1][3] is word and abs(groups[-1][-1][1]-start)<.06:
                groups[-1][-1][1]=end; continue
            prev=groups[-1] if groups else []
            if not prev or len(prev)>=(2 if fs>105*k else 3) or sum(len(a[2]) for a in prev)+len(word["word"])>min(15,max(7,int(w*1.13/max(1,fs)))) or start-prev[-1][1]>.26 or prev[-1][3].get("speaker")!=word.get("speaker") or re.search("[.?!,]$",prev[-1][2]):groups.append([])
            groups[-1].append([start,end,escape(word["word"]),word])
    y=bound(t.get("captionY",76),15,88)/100
    if reaction and t.get("cameraOn",True) and t.get("canvasMode")!="Fill":
        cy=float(t.get("cameraY",68))/100
        gap=t["camera"]*.005*w/h+fs*.53/h+.016
        if "cameraY" in t and abs(y-cy)<gap:y=cy+gap if cy+gap<=.87 else max(.14,cy-gap)
        elif "cameraY" not in t and .57<y<.73:y=.75
    for g in (groups if t.get("captionsOn",True) else []):
        g.sort(key=lambda v:v[0])
        for i,(a,b,word,src) in enumerate(g):
            if i+1<len(g):b=min(b+.24,g[i+1][0])
            if t.get("captionLook"):
                def color(key):
                    v=str(t.get(key,""))
                    return v if re.fullmatch("[A-Fa-f0-9]{6}",v) else "FFFFFF"
                text=" ".join(("{\\c&H"+color("captionActive" if j==i else "captionBase")+"&}"+v[2].upper()) for j,v in enumerate(g))
                if t["captionLook"]=="Neon":text=r"{\blur1.4\shad3\4c&HFF41FF&}"+text
            elif reaction:
                text=" ".join(("{\\c&H"+accent+"&}" if j==i else "{\\c&HFFFFFF&}")+v[2].upper() for j,v in enumerate(g))
            else:
                color={"Right":"FFFFFF","Guest":"FFE099","Third":"FFE099"}.get(src.get("speaker"),"69FF58")
                text="{\\c&H"+color+"&}"+" ".join(v[2] for v in g)
            n=sum(len(v[2])+1 for v in g)
            adjust=min(fs,int(w*1.26/max(n,1)))
            anim=r"\fscx94\fscy94\t(0,80,\fscx100\fscy100)" if i==0 and t.get("motion")=="Pop" else ""
            if t.get("motion")=="Bounce" and i==0:anim=r"\fscx84\fscy84\t(0,70,\fscx105\fscy105)\t(70,138,\fscx100\fscy100)"
            if t.get("motion")=="Fade":anim=r"\fad(40,38)"
            if i==0 and t.get("motion") not in ("Bounce","Fade","Pop"):anim=motion(t.get("motion"))
            if font!="Impact":adjust=min(adjust,int(w*1.08/max(n,1)))
            add(a,b,"Words",y,"{\\fs"+str(adjust)+anim+"}"+text)
    rows.extend(graphics(t,w,h,spans,total))
    file.write_text(info+"".join(rows),encoding="utf-8-sig")
def compile_graph(p,c,words,w,h,file):
    from media import probe
    t=c["timeline"];rate=Fraction(int(t["outputRate"].split()[0])) if t.get("outputRate") in ("24 fps","25 fps","30 fps","50 fps","60 fps") else fps(p);hz=float(rate)
    if t.get("sourceId")!=p["id"]:raise ValueError("This sequence belongs to another source.")
    spans,total=plan(c,hz)
    captions(c,words,w,h,spans,total,file)
    args=[];g=[];streams=""
    for i,x in enumerate(spans):
        d=x["dur"];length=x["b"]-x["a"]
        args+=["-threads","1","-ss",round(x["a"],6),"-t",round(length,6),"-i",p["path"]]
        rev="reverse," if x["rev"] else ""
        fade=f"fade=in:d={x['fade']:.5f}," if x["fade"] else ""
        nextfade=spans[i+1]["fade"] if i+1<len(spans) else 0
        if nextfade:fade+=f"fade=out:st={max(0,d-nextfade):.5f}:d={nextfade:.5f},"
        g.append(f"[{i}:v]{rev}setpts=(PTS-STARTPTS)/{x['r']:.8f},fps={rate},tpad=stop_mode=clone:stop_duration={d:.6f},trim=end_frame={x['frames']},{fade}setpts=PTS-STARTPTS[v{i}]")
        rv="areverse," if x["rev"] else ""
        a=f"[{i}:a]aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo,{rv}asetpts=PTS-STARTPTS,atempo={x['r']:.7f}," if p["audio"] else "anullsrc=r=48000:cl=stereo,"
        g.append(a+f"apad,atrim=duration={d:.8f},asetpts=PTS-STARTPTS[a{i}]")
        v=f"v{i}"
        if i and x["transition"] in TRANSITIONS and x["blend"]>0:
            name=TRANSITIONS[x["transition"]]
            g.append(f"[{v}]settb=AVTB,format=yuv444p[in{i}]")
            g.append(f"[still{i}][in{i}]xfade=transition={name}:offset=0:duration={x['blend']:.6f},fps={rate},tpad=stop_mode=clone:stop_duration=0.2,trim=end_frame={x['frames']},setpts=PTS-STARTPTS,format=yuv420p[m{i}]")
            v=f"m{i}"
        if i+1<len(spans) and spans[i+1]["transition"] in TRANSITIONS and spans[i+1]["blend"]>0:
            g.append(f"[{v}]split[body{i}][last{i}]")
            g.append(f"[last{i}]trim=start_frame={x['frames']-1},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=1.1,settb=AVTB,format=yuv444p[still{i+1}]")
            v=f"body{i}"
        streams+=f"[{v}][a{i}]"
    g.append(streams+f"concat=n={len(spans)}:v=1:a=1[vid][aud]")
    split=bound(t["split"],20,80)/100
    side=t["side"]=="Left"
    def rect(prefix):
        x=bound(t[prefix+"X"],0,90);y=bound(t[prefix+"Y"],0,90)
        cw=bound(t[prefix+"W"],10,100-x);ch=bound(t[prefix+"H"],10,100-y)
        return f"crop=trunc(iw*{cw}/200)*2:trunc(ih*{ch}/200)*2:iw*{x}/100:ih*{y}/100"
    if t.get("composition")=="Corner camera":cam=rect("cam");bg=rect("game")
    elif t.get("composition")=="Full source":cam=bg="null"
    else:
        cam=f"crop=trunc(iw*{split if side else 1-split}/2)*2:ih:{'0' if side else 'iw-ow'}:0"
        bg=f"crop=trunc(iw*{1-split if side else split}/2)*2:ih:{'iw-ow' if side else '0'}:0"
    zoom=bound(t.get("zoom",1),1,2)
    keys=sorted((outtime(spans,float(k["at"])),bound(k["x"],0,100)/100) for k in t["keys"][:15] if outtime(spans,float(k["at"])) is not None)
    xexpr=str(keys[-1][1]) if keys else ".5"
    for (a,u),(b,v) in reversed(list(zip(keys,keys[1:]))):
        f=f"clip((t-{a})/{max(.01,b-a)},0,1)"
        if t["ease"]=="Smooth":f=f"({f}*{f}*(3-2*{f}))"
        xexpr=f"if(lte(t,{b}),{u}+({v-u})*{f},{xexpr})"
    def fill(width,height,z=1):
        return f"scale={2*round(width*z/2)}:{2*round(height*z/2)}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={width}:{height}:'(iw-ow)*({xexpr})':(ih-oh)/2,setsar=1"
    pre=rotate(t.get("rotation"))
    if t.get("stabilize"):pre+="deshake=rx=16:ry=16:edge=mirror,"
    g.append("[vid]"+pre+"split[face][desk]")
    if t.get("canvasMode")=="Fill" or c.get("aspect","9:16") in ("16:9","1:1","4:5"):
        g.extend(["[face]nullsink",f"[desk]{fill(w,h,zoom)}[base]"])
    elif t.get("fullFrame"):
        g.extend(["[face]nullsink", "[desk]split[back][front]",
            f"[back]scale={w//4}:{h//4},boxblur=14:2,eq=brightness=-0.20,scale={w}:{h}[blur]",
            f"[front]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[full]",
            "[blur][full]overlay=(W-w)/2:(H-h)/2[base]"])
    elif t["layout"]=="Interview":
        top=round(h*bound(t["panel"],36,57)/200)*2
        g.extend([f"[face]{cam},{fill(w,top,zoom)}[sp]",f"[desk]{bg},{fill(w,h-top)}[ctx]","[sp][ctx]vstack[base]"])
    else:
        size=2*round(w*bound(t["camera"],12,65)/200)
        blur=round(bound(t.get("blur",15),0,min(28,w//16)))
        height=size if t.get("mask")!="Box" else 2*round(size*.36)
        posx=bound(t.get("cameraX",3.2),0,100)/100
        posy=bound(t.get("cameraY",68),0,100)/100
        g.extend([f"[desk]{bg},split[back][scr]",f"[back]scale={w//4}:{h//4},boxblur={blur}:2,eq=brightness=-0.19,scale={w}:{h}[blur]",f"[scr]scale={w}:{round(.415*h/2)*2}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[context]","[blur][context]overlay=(W-w)/2:(H-h)/2[stage]"])
        mask=",format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='if(lte(hypot(X-W/2,Y-H/2),W/2-1),255,0)'" if t.get("mask")=="Circle" else ""
        if t.get("cameraOn",True):
            px=f"min(W-w,W*{posx})";py=f"clip(H*{posy}-h/2,0,H-h)" if "cameraY" in t else "H*.745-h"
            g.extend([f"[face]{cam},{fill(size,height,zoom)}{mask}[sp]",f"[stage][sp]overlay=x='{px}':y='{py}'[base]"])
        else:g.extend(["[face]nullsink","[stage]null[base]"])
    idx=len(spans);extras=[];quiet=[]
    layers=t.get("overlays",[])[:6].copy()
    if c.get("broll"):layers.append(dict(path=c["broll"],at=c["start"]+float(c.get("placement",0)),width=100,x=0,y=0,duration=4))
    src="base"
    # Keep editable positioning, opacity and audio when a cutaway is customized.
    from supo.broll_overlay import normalize_broll_overlays,broll_overlay_graph
    stock=[];stock_ids=set()
    for layer in layers:
        if not layer.get("autoRoll") or layer.get("mute") or not layer.get("fill") or layer.get("audio","Mute")!="Mute" or layer.get("opacity",100)!=100 or layer.get("crop") or layer.get("rotation") or layer.get("keyColor") in ("Green","Blue","Black"):
            continue
        pos=outtime(spans,layer["at"])
        if pos is None:continue
        file_path=Path(layer["path"])
        if not file_path.is_file():raise ValueError("B-roll file moved. Replace or remove it in Layers.")
        stock_ids.add(id(layer))
        stock.append(dict(start=pos,path=file_path,duration=bound(layer["duration"],.08,total),offset=bound(layer.get("offset",0),0,100000)))
    shots=normalize_broll_overlays(stock,total,min_duration=.08)
    if shots and len(shots)==len(stock):
        for shot in shots:
            offset=shot["offset"]
            if offset>=probe(shot["path"])["duration"]:raise ValueError("B-roll offset exceeds footage duration.")
            args+=["-threads","1","-ss",offset,"-t",shot["duration"]+.5,"-i",shot["path"]]
            shot["offset"]=0
        fragment,label=broll_overlay_graph("[base]",shots,w,h,idx)
        g.append(fragment);idx+=len(shots);src=label[1:-1]
        layers=[x for x in layers if id(x) not in stock_ids]
    for layer in layers:
        when=outtime(spans,layer["at"])
        if when is None or layer.get("mute"):continue
        path=Path(layer["path"])
        length=bound(layer["duration"],.08,total)
        offset=bound(layer.get("offset",0),0,100000)
        if path.suffix.lower() in (".png",".jpg",".jpeg",".webp") and path.is_file():args+=["-loop","1","-framerate",str(rate)]
        else:
            meta=probe(path)
            if offset>=meta["duration"]:raise ValueError("Layer begins beyond its source.")
            args+=["-ss",offset]
            length=min(length,meta["duration"]-offset)
            if layer.get("audio") in ("Mix","Replace"):
                if not meta["audio"]:raise ValueError("No audio in this layer. Select Mute.")
                gain=bound(layer.get("gain",0),-60,6)
                g.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,atrim=duration={length},volume={gain}dB,adelay={round(when*1000)}:all=1[lay{idx}]")
                extras.append(f"[lay{idx}]")
                if layer.get("audio")=="Replace":quiet.append(f"volume=0:enable='between(t,{when},{when+length})',")
        wd=2*round(w*bound(layer["width"],10,100)/200);xx=bound(layer["x"],0,95);yy=bound(layer["y"],0,95)
        args+=["-t",length,"-i",path]
        filters=rotate(layer.get("rotation"))
        k=bound(layer.get("crop",0),0,39)/100
        if k:filters+=f"crop=trunc(iw*{1-2*k}/2)*2:trunc(ih*{1-2*k}/2)*2,"
        if layer.get("fill"):filters+=f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},";xx=yy=0
        else:filters+=f"scale={wd}:-2,"
        key={"Green":"0x00ff00","Blue":"0x0000ff","Black":"0x000000"}.get(layer.get("keyColor"))
        if key:filters+=f"format=rgba,colorkey={key}:0.26:0.08,"
        opacity=bound(layer.get("opacity",100),0,100)/100
        if opacity<1:filters+=f"format=rgba,colorchannelmixer=aa={opacity},"
        g.extend([f"[{idx}:v]{filters}setpts=PTS-STARTPTS+{when}/TB[ol{idx}]",f"[{src}][ol{idx}]overlay=x=W*{xx}/100:y=H*{yy}/100:eof_action=pass[base{idx}]"])
        src="base"+str(idx);idx+=1
    punches=[]
    for mark in t.get("fx",[])[:16]:
        if mark.get("kind")!="Punch" or mark.get("mute"):continue
        when=outtime(spans,float(mark["at"]))
        if when is None:continue
        end=when+bound(mark.get("duration",.56),.12,3)
        punches.append(f"between(t,{when:.5f},{end:.5f})")
    if punches:
        amount=bound(t.get("punchZoom",1.07),1.01,1.2)
        pw=round(w/amount/2)*2;ph=round(h/amount/2)*2
        g.extend([f"[{src}]split[steady][impact]",f"[impact]crop={pw}:{ph},scale={w}:{h},setsar=1[closeup]",f"[steady][closeup]overlay=enable='{'+'.join(punches)}'[accented]"])
        src="accented"
    look=bound(t["intensity"],0,100)/100
    effect={"Warm":f"colorbalance=rs={.13*look}:bs={-.11*look},","Vivid":f"eq=saturation={1+.6*look}:contrast={1+.11*look},","Mono":f"hue=s={1-look},"}.get(t["style"],"")
    bri,con,sat=bound(t.get("brightness",0),-.5,.5),bound(t.get("contrast",1),.3,2),bound(t.get("saturation",1),0,2.5)
    if (bri,con,sat)!=(0,1,1):effect+=f"eq=brightness={bri}:contrast={con}:saturation={sat},"
    warm=bound(t.get("temperature",0),-1,1)
    if warm:effect+=f"colorbalance=rs={warm*.18}:bs={-warm*.18},"
    sharp=bound(t.get("sharpness",0),0,1.5)
    if sharp:effect+=f"unsharp=5:5:{sharp}:5:5:0,"
    px=round(bound(t.get("chromatic",0),0,12)*w/1080)
    if px:effect+=f"rgbashift=rh={px}:bh=-{px},format=yuv420p,"
    if t.get("motionBlur"):effect+="tmix=frames=3:weights='1 2 6',"
    border=max(2,round(w/165))
    effect+={
        "Film grain":"noise=alls=8:allf=t+u,",
        "Cinema":"drawbox=y=0:w=iw:h=ih*0.057:color=black:t=fill,drawbox=y=ih*0.943:w=iw:h=ih*0.057:color=black:t=fill,",
        "Neon":f"drawbox=color=0x37eaff@0.82:t={border},",
        "Postcard":f"drawbox=color=white@0.95:t={border*3},",
        "Scanlines":"drawgrid=w=iw:h=6:t=1:color=black@0.19,",
        "Grid":"drawgrid=w=iw/3:h=ih/3:t=2:color=white@0.32,",
        "Vignette":"vignette=PI/4,",
        "Projector":"vignette=PI/5,noise=alls=7:allf=t+u,eq=saturation=0.65,",
        "VHS":"chromashift=cbh=3:crh=-3,drawgrid=w=iw:h=5:t=1:color=black@0.15,noise=alls=5:allf=t+u,",
        "Ice":"colorbalance=rs=-0.06:bs=0.13,drawbox=color=0x9adaff@0.82:t=4,"
    }.get(t.get("overlayStyle"),"")
    for m in t.get("fx",[])[:16]:
        if m.get("mute"):continue
        when=outtime(spans,float(m["at"]))
        if when is None:continue
        until=when+bound(m.get("duration",.3),.08,3)
        fx={"Flash":"drawbox=color=white@0.25:t=fill","Chromatic":"rgbashift=rh=8:bh=-8","Mono":"hue=s=0","Soften":"gblur=sigma=4","Glow":"eq=brightness=0.09:saturation=1.6","Invert":"negate=negate_alpha=0","Speed lines":"drawgrid=w=iw:h=9:t=2:color=white@0.19"}.get(m["kind"])
        if fx:effect+=f"{fx}:enable='between(t,{when},{until})',format=yuv420p,"
    for field in ("intro","outro"):
        v=bound(t.get(field,0),0,min(total/2,3))
        if v:effect+=("fade=in:d=" if field=="intro" else f"fade=out:st={total-v}:d=")+str(v)+","
    g.append(f"[{src}]{effect}ass={file.name},setsar=1,fps={rate},format=yuv420p[v]")
    gain=bound(t["dialogue"],-60,9)
    norm="dynaudnorm=f=150:g=7:p=.9:m=3," if c.get("normalize") else ""
    if t.get("cleanVoice"):norm="highpass=f=78,afftdn=nf=-26,acompressor=threshold=0.15:ratio=2:attack=12:release=160,"+norm
    norm+="".join(quiet)
    g.append(f"[aud]{norm}volume={gain}dB[dialog]")
    snd="[dialog]";n=1
    music=t.get("music")
    if music and not music.get("mute"):
        path=sound_path(music,"bed")
        args+=["-stream_loop","-1","-t",round(total,6),"-i",path]
        db=bound(music.get("gain",-14),-60,6)
        g.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={total:.6f},asetpts=PTS-STARTPTS,afade=in:d=0.28,afade=out:st={max(0,total-.6):.6f}:d=0.6,volume={db}dB[music]")
        idx+=1
        if music.get("duck",True):
            g.extend(["[dialog]asplit[voiceout][key]","[music][key]sidechaincompress=threshold=0.04:ratio=5:attack=12:release=320[under]"])
            snd="[voiceout][under]"
        else:snd+="[music]"
        n+=1
    snd+="".join(extras);n+=len(extras)
    if len(t["cues"])>32 or len(t.get("fx",[]))>16 or len(t.get("overlays",[]))>6:raise ValueError("Use up to 32 cues, 16 effects and 6 media layers.")
    cues=t["cues"].copy()
    if c.get("voice"):cues.append(dict(at=c["start"]+float(c.get("voiceAt",0)),path=c["voice"],duration=total,gain=c.get("voiceGain",0),fade=.05))
    for i,o in enumerate(cues):
        when=outtime(spans,float(o["at"]))
        if when is None or o.get("mute"):continue
        if t.get("soundMix")=="Off" and not o.get("path"):continue
        dur=bound(o["duration"],.05,total)
        fade=bound(o.get("fade",.08),.01,dur/2)
        gain=bound(o["gain"],-60,6)
        if t.get("soundMix")=="Punchy" and not o.get("path"):gain=min(-4,gain+10)
        if o.get("path") or o.get("asset"):
            path=sound_path(o,"fx")
            pitch=bound(o.get("pitch",1),.5,2)
            args+=["-ss",bound(o.get("offset",0),0,100000),"-t",dur*pitch,"-i",path]
            fx=f"[{idx}:a]aresample=48000,asetrate={round(48000*pitch)},aresample=48000,asetpts=PTS-STARTPTS";idx+=1
        elif o.get("kind")=="Whoosh":
            fx=f"anoisesrc=r=48000:d={dur}:a=.85:seed=41,highpass=f=285,lowpass=f=4400,afade=in:d={dur*.4},volume=2.4"
        elif t.get("finish")=="Spotlight":
            expr="(0.78*sin(2*PI*(79*t+3.2*(1-exp(-65*t))))+0.3*sin(2*PI*186*t)+0.19*sin(2*PI*950*t)*exp(-37*t))*exp(-11*t)" if o.get("kind")=="Impact" else "0.8*sin(2*PI*(595*t-9*(1-exp(-52*t))))*exp(-19*t)"
            fx=f"aevalsrc='{expr}':s=48000:d={dur}"
        else:fx=f"sine=frequency={105 if o.get('kind')=='Impact' else 570}:duration={dur}:sample_rate=48000,volume=4"
        attack=.004 if t.get("soundMix")=="Punchy" and not o.get("path") else .012
        g.append(f"{fx},apad,atrim=duration={dur},afade=in:d={attack},afade=out:st={dur-fade}:d={fade},volume={gain}dB,adelay={round(when*1000)}:all=1[s{i}]")
        snd+=f"[s{i}]";n+=1
    g.append(snd+f"amix=inputs={n}:duration=first:normalize=0,alimiter=limit=.87:latency=1[mix]")
    return args,";".join(g).replace("d=.012","d=0.012"),["-map","[v]","-map","[mix]","-c:a","aac","-b:a","192k","-ar","48000"],total
