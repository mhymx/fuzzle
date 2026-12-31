"""Run against a staged Windows app with a spoken source and a keyword-named cutaway.

python batch_e2e.py APP TEST_FOLDER RECORDING CUTAWAY [--quick]
Use a dedicated empty folder. The test never invokes the installer.
"""
import json, os, secrets, shutil, socket, subprocess, sys, time, urllib.request
from pathlib import Path

app, home, source, insert = [Path(x).resolve() for x in sys.argv[1:5]]
home.mkdir(exist_ok=True,parents=True)
roll = home/"B-roll"
roll.mkdir(exist_ok=True)
shutil.copyfile(insert,roll/insert.name)
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port = sock.getsockname()[1]
key = secrets.token_hex(20)
base = "http://127.0.0.1:"+str(port)
def api(name,data=None):
    request = urllib.request.Request(base+"/api/"+name,headers={"X-Studio":key,"Content-Type":"application/json"},
        data=json.dumps(data).encode() if data is not None else None)
    return json.load(urllib.request.urlopen(request,timeout=60))

def wait(i):
    deadline = time.monotonic()+600
    while time.monotonic()<deadline:
        state = api("state")
        j = next(x for x in state["jobs"] if x["id"]==i)
        if j["state"] not in ("working","queued"):
            print(j["kind"],j["state"],j["message"],j.get("seconds"),flush=True)
            assert j["state"]=="done",j
            return j
        time.sleep(1)
    raise TimeoutError(i)

def run(kind,**opts):
    return wait(api("queue",dict(kind=kind,**opts))["id"])

log = (home/"run.log").open("ab")
proc = subprocess.Popen([app/"runtime/python.exe","-B",app/"api/service.py"],cwd=app,
    env=dict(os.environ,FUZZLE_HOME=str(home),FUZZLE_PORT=str(port),FUZZLE_KEY=key),
    creationflags=0x8000000,stdout=log,stderr=log)
try:
    for i in range(180):
        if proc.poll() is not None:raise RuntimeError("Check run.log")
        try:
            api("state")
            break
        except OSError:time.sleep(.3)
    api("prefs",dict(profile="Offline",engine="Signals",model="",language="en",mode="Off",theme="Graphite"))
    pid = run("Import",path=str(source))["project"]
    opts = dict(project=pid,editing="Find highlights",layout="Director",finish="Classic",
                count=3,spread=True,preview=False,fresh=False,style="Best",length=18,autoRoll=True,
                pauseCut=True,pauseMs=1200,fillerCut=True,phrases="actually,basically",
                framing="Full frame 9:16",captionLook="Hormozi",durationMode="Short")
    j = run("Auto Edit",**opts,renderAll=True)
    assert j["momentCount"]>=2,j
    state = api("state")
    children = [x for x in state["jobs"] if x["id"].startswith(j["id"]+"-")]
    assert len(children)==j["momentCount"]
    clips=[api("clip",dict(project=pid,id=x["id"].split("-")[-1])) for x in children]
    clips.sort(key=lambda c:c["start"])
    assert all(c["end"]<=n["start"]+.45 for c,n in zip(clips,clips[1:]))
    assert all(15<=c["end"]-c["start"]<=30 and sum(c["virality"].values())==c["score"] for c in clips)
    assert all(c["timeline"]["cleanup"]["pause_threshold_ms"]==1200 for c in clips)
    print([(c["start"],c["end"],c["score"],len(c["timeline"]["cuts"]),len(c["timeline"]["overlays"])) for c in clips],flush=True)
    (home/"clips.json").write_text(json.dumps(clips))
    assert any(c["timeline"]["overlays"] for c in clips)
    for x in children:
        job=wait(x["id"])
        export=next(e for e in api("state")["exports"] if e["id"]==job["result"])
        subprocess.run([app/"bin/ffmpeg.exe","-v","error","-xerror","-i",export["path"],"-map","0:v","-map","0:a","-f","null","-"],check=True)
        print(export["path"],flush=True)
    if "--quick" not in sys.argv:
        for frame,look,mode in zip(["Speaker pan","Auto 9:16","Original","Split-screen","Full frame 9:16","Original","Auto 9:16"],
            ["Default","MrBeast","Minimal","TikTok","Neon","Podcast","Off"],["Auto","Medium","Long","Short","Custom","Custom","Custom"]):
            j=run("Auto Edit",**dict(opts,framing=frame,captionLook=look,durationMode=mode,count=1,autoRoll=False))
            c=api("clip",dict(project=pid,id=j["clip"]))
            t=c["timeline"]
            assert (t.get("captionLook")==look if look!="Off" else not t["captionsOn"])
            if mode in ("Medium","Long"):
                lo,hi=(30,60) if mode=="Medium" else (60,120)
                assert lo<=c["end"]-c["start"]<=hi
            if frame=="Original":assert c["aspect"]=="Original"
            if frame=="Split-screen":assert t["layout"]=="Interview"
            t["cuts"]=[dict(t["cuts"][0],end=min(c["end"],t["cuts"][0]["start"]+3))]
            run("Preview",project=pid,clip=c)
    print("PASS",flush=True)
finally:
    try:api("shutdown",{})
    except OSError:proc.terminate()
    proc.wait(25)
    log.close()
