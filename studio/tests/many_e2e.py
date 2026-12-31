"""Generate a silent synthetic video and exercise one complete 30-moment batch."""
import json, os, secrets, socket, subprocess, sys, time, urllib.request
from pathlib import Path
app, home = (Path(x).resolve() for x in sys.argv[1:3])
home.mkdir(exist_ok=True,parents=True)
source=home/"benchmark.mp4"
if not source.exists():
    subprocess.run([app/"bin/ffmpeg.exe","-loglevel","error","-nostdin","-f","lavfi","-i",
                    "testsrc2=size=320x180:rate=2:duration=730","-c:v","libx264","-threads","2",
                    "-preset","ultrafast","-an",source],check=True)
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

    result=run("Auto Edit",project=pid,editing="Find highlights",layout="Director",finish="Classic",durationMode="Short",
               count=30,spread=True,preview=False,fresh=False,style="Best")
    assert result["momentCount"]==30,result
    project=next(p for p in api("state")["projects"] if p["id"]==pid)
    rows=sorted([x for x in project["clips"] if x["batch"]==project["batch"]],key=lambda c:c["start"])
    assert len(rows)==30 and all(x["end"]<=y["start"] for x,y in zip(rows,rows[1:]))
    assert all(r.get("poster") and r.get("timeline") for r in rows)
    print("30 distinct intervals",rows[0]["start"],rows[-1]["end"],flush=True)
    c=api("clip",dict(project=pid,id=rows[-1]["id"]))
    run("Preview",project=pid,clip=c)
    print("PASS",flush=True)
finally:
    try:api("shutdown",{})
    except OSError:proc.terminate()
    proc.wait(25)
    log.close()
