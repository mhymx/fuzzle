"""End-to-end FFmpeg exercising every transition plus media layers, external cues and ducked music."""
import tempfile,os,subprocess,json
from pathlib import Path
import timeline, storage
app=storage.APP
def exec_ff(*args):
    subprocess.run([str(app/'bin/ffmpeg.exe'),"-hide_banner","-v","error","-xerror","-y","-filter_complex_threads","2",*map(str,args)],check=True)
with tempfile.TemporaryDirectory() as d:
    old=os.getcwd()
    try:
        os.chdir(d)
        src=Path(d)/"media sample.mp4"
        img=Path(d)/"art.png"
        exec_ff("-f","lavfi","-i","testsrc2=size=320x180:rate=24:duration=8","-f","lavfi","-i","sine=duration=8:sample_rate=48000","-c:v","libx264","-threads","2","-c:a","aac",src)
        exec_ff("-i",src,"-frames:v",1,img)
        p=dict(id="local",path=src,width=320,height=180,rate="24/1",duration=8,audio=True)
        c=dict(start=0,end=8,hook="Fuzzle sample",ranking={})
        timeline.create(p,c,dict(points=[],energy=[],segments=[]),dict(layout="Reaction"))
        t=c["timeline"]
        t.update(motionBlur=True,chromatic=2,overlays=[dict(path=img,at=1,width=20,duration=.8,x=0,y=10),dict(path=src,at=2,width=20,duration=1,x=40,y=10)],
          cues=[dict(path=src,at=0,gain=-13,fade=.04,duration=1),dict(path=app/"Sounds/fx01.mp3",at=2,gain=-15,duration=.8,pitch=.75)],
          fx=[dict(at=i*.35,duration=.16,kind=kind,text="wow") for i,kind in enumerate(["Chromatic","Soften","Invert","Glow","Mono","Speed lines","Flash","Punch","Tag"])])
        t.update(brightness=.08,temperature=-.15,saturation=1.2,contrast=1.12,sharpness=.25,cleanVoice=True,
                 graphics=[dict(kind="Text",text="A new headline",at=.01,duration=1.8,x=40,y=27,width=65,fill="#ffea33",stroke="#171615",animation="Slide left"),
                           dict(kind="Triangle",points=[dict(x=50,y=1),dict(x=100,y=100),dict(x=0,y=100)],at=.2,duration=1,x=50,y=50,width=30,fill="#14eaff",stroke="#142128",animation="Pulse")])
        t["overlays"][0].update(crop=8,rotation="90",keyColor="Blue",opacity=70)
        t["overlays"][1].update(offset=1,audio="Replace",gain=-14,fill=True)
        names=list(timeline.TRANSITIONS)
        for i,overlay in enumerate(["VHS","Cinema","Grid","Postcard","Scanlines","Vignette","Projector","Film grain","Ice","Neon"]):
            t.update(stabilize=i==0,rotation="180" if i==1 else "0")
            c["aspect"]="1:1" if i==1 else "9:16"
            batch=["Cut"]+names[3*i:3*i+3]
            t["cuts"]=[dict(start=k,end=k+1,transition=v,fade=.21) for k,v in enumerate(batch)]
            t.update(overlayStyle=overlay,music=dict(path=src,gain=-17,duck=True) if i%2 else dict(asset="bed03",gain=-13,duck=True))
            args,g,maps,length=timeline.compile_graph(p,c,[],270,480,Path("test.ass"))
            exec_ff(*args,"-filter_complex",g,*maps,"-c:v","libx264","-preset","ultrafast","-threads","2","result.mp4")
            info=json.loads(subprocess.check_output([app/"bin/ffprobe.exe","-v","error","-show_streams","-of","json","result.mp4"]))
            video,audio=info["streams"]
            assert abs(float(audio["duration"])-length)<.05 and int(video["nb_frames"])==round(24*length),(batch,video["nb_frames"],audio["duration"])
            print(overlay,batch,video["nb_frames"])
    finally:os.chdir(old)
