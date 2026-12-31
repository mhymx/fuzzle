"""Verified GGUF catalogue. Only start a server for a selected job."""

import subprocess, time, urllib.request, socket
import psutil
import storage as db
from pathlib import Path
import os,json,threading,atexit

CATALOG = {
    "Qwen3 0.6B · Q8_0": (
        "Qwen3-0.6B-GGUF",
        "23749fefcc72300e3a2ad315e1317431b06b590a",
        "Qwen3-0.6B-Q8_0.gguf",
        639446688,
        "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031",
    ),
    "Qwen2.5 1.5B · Q4_K_M": (
        "Qwen2.5-1.5B-Instruct-GGUF",
        "91cad51170dc346986eccefdc2dd33a9da36ead9",
        "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        1117320736,
        "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
    ),
    "Qwen3 1.7B · Q8_0": (
        "Qwen3-1.7B-GGUF",
        "90862c4b9d2787eaed51d12237eafdfe7c5f6077",
        "Qwen3-1.7B-Q8_0.gguf",
        1834426016,
        "061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a",
    ),
    "Qwen3 4B · Q4_K_M": (
        "Qwen3-4B-GGUF",
        "bc640142c66e1fdd12af0bd68f40445458f3869b",
        "Qwen3-4B-Q4_K_M.gguf",
        2497280256,
        "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
    ),
    "Granite MoE 1B · Q4_K_M": ("bartowski/granite-3.0-1b-a400m-instruct-GGUF","0e1c3cecaa6e49ac0721be91ef441ec72eae62d4","granite-3.0-1b-a400m-instruct-Q4_K_M.gguf",821845024,"074f09e13484e54e73c93830d34e9fa9917a6319fb8bae762a22594b9b4da0dc"),
    "GPT-OSS 20B · Q4_K_M": ("unsloth/gpt-oss-20b-GGUF","d449b42d93e1c2c7bda5312f5c25c8fb91dfa9b4","gpt-oss-20b-Q4_K_M.gguf",11624759488,"c27536640e410032865dc68781d80a08b98f8db5e93575919af8ccc0568aeb4f"),
    "Qwen3 30B A3B · Q4_K_M": ("Qwen3-30B-A3B-GGUF","e4d4bafdfb96a411a163846265362aceb0b9c63a","Qwen3-30B-A3B-Q4_K_M.gguf",18556685824,"0d003f6662faee786ed5da3e31b29c978de5ae5d275c8794c606a7f3c01aa8f5"),
    "LFM2.5 350M · Q4_K_M": ('LiquidAI/LFM2.5-350M-GGUF', '657e078c94084481950a2d555a941481f715536b', 'LFM2.5-350M-Q4_K_M.gguf', 229312224, '7e6f72643caafc9a68256686638c4d7916f2cec76d1df478d4c3ddcd95a6aed4'),
}
REGISTRY_VERSION=3
ENDPOINTS={"Ollama":(11434,""),"Magnitude":(10100,"/inference"),"llama.cpp":(8080,""),"llama-swap":(9292,""),"AirLLM bridge":(8090,"")}
CPU,SWAP,GPU,AIR,MAG=LOCAL=("Bundled llama.cpp","Managed llama-swap","llama.cpp Vulkan","AirLLM CPU","Magnitude managed")
AIRMODEL="SmolLM2-135M-Instruct"
extras=db.HOME.parent/"FuzzleRuntimes"
# A portable runtime may also live next to the application.
if not (extras/"Air").exists():extras=Path(db.HOME.anchor)/"VideoProduction/FuzzleRuntimes"
air=extras/"Air"
mag=Path(os.environ["LOCALAPPDATA"])/"Programs/Magnitude CLI/magnitude.exe"
lock=threading.RLock()
process=active=url=None
alias="editor"
last_error={}
def endpoint(provider):
    port,route=ENDPOINTS[provider]
    return "http://127.0.0.1:"+str(port)+route

def installed(runtime):
    return {CPU:db.APP/"Inference/llama-server.exe",GPU:db.APP/"Vulkan/llama-server.exe",SWAP:db.APP/"Inference/llama-swap.exe",AIR:air/"air/Scripts/python.exe",MAG:mag}[runtime].is_file()
def inventory():
    choices=[c["name"] for c in catalog() if c["installed"]]
    result=[]
    for name in LOCAL:
        ready=installed(name)
        items=choices if name!=AIR else ([AIRMODEL] if (air/"AirWeights/splitted_model/lm_head.safetensors").exists() else [])
        if name==MAG:items=[x for x in items if x.startswith("LFM")]
        high=bool(process and process.poll() is None and active and active[0]==name)
        state="Active" if high else "Absent" if not ready else "Failed" if name in last_error else "Installed · idle" if items else "No weights"
        result.append(dict(name=name,state=state,owned=high,model=active[1] if high else "",models=[dict(name=k) for k in items],error=last_error.get(name),version={CPU:"b13852 · CPU",GPU:"b13852 · Vulkan",SWAP:"v287 · CPU",AIR:"2.11.0 · CPU",MAG:"CLI · 10100/inference"}[name],available=ready,managed=True))
    return result

def path(name):
    return db.cleanpath(db.ROOT / "Models" / CATALOG[name][2])


def catalog():
    return [
        dict(
            name=name,
            bytes=n,
            path=str(path(name)),
            installed=path(name).exists() and path(name).stat().st_size == n,
            memory=round(n / db.GB + 1.15, 2),
            hash=h,
        )
        for name, (_, _, _, n, h) in CATALOG.items()
    ]


def fetch(name, check, show):
    if db.prefs().get("profile") == "Offline":
        raise ValueError("Switch out of Offline to download a model.")
    repo, version, file, n, digest = CATALOG[name]
    if "/" not in repo:repo="Qwen/"+repo
    target = path(name)
    temp = target.with_suffix(".gguf.part")
    if target.exists():
        raise ValueError("File already present. Keep existing weights.")
    offset = temp.stat().st_size if temp.exists() else 0
    db.guard(n - offset)
    if offset < n:
        req = urllib.request.Request(
            f"https://huggingface.co/{repo}/resolve/{version}/{file}",
            headers={"Range": f"bytes={offset}-"} if offset else {},
        )
        with urllib.request.urlopen(req, timeout=40) as resp:
            if resp.status != 206:
                offset = 0
            with temp.open("ab" if offset else "wb") as out:
                last = -1
                while chunk := resp.read(1024 * 1024):
                    check()
                    out.write(chunk)
                    offset += len(chunk)
                    if offset > n:
                        raise ValueError("Unexpected download size")
                    if offset * 100 // n != last:
                        last = offset * 100 // n
                        show("Downloading " + name, last)
    show("Checking model integrity", 99)
    if db.fingerprint(temp, check) != digest:
        temp.unlink()
        raise ValueError("Model did not match upstream checksum. Retry the download.")
    temp.rename(target)
    db.save("weights", name, dict(sha256=digest, mtime=target.stat().st_mtime_ns))


def remove(name):
    t = path(name)
    if t.exists() and db.get("weights", name) and db.fingerprint(t) == CATALOG[name][4]:
        t.unlink()
        s = db.prefs()
        if s.get("model") == name:
            s.update(engine="Signals", model="")
            db.save("prefs", "user", s)
    else:
        raise ValueError("Only verified weights installed by this app can be removed.")


def freeport():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]



def close():
    global process,active
    with lock:
        if process and process.poll() is None:
            try:
                children=psutil.Process(process.pid).children(recursive=True)
                for x in reversed(children):
                    try:x.terminate()
                    except psutil.Error:pass
                psutil.wait_procs(children,timeout=4)
            except psutil.Error:pass
            process.terminate()
            process.wait(timeout=8)
        process=active=None
atexit.register(close)

def cli(*args):
    # The first Vulkan load compiles shaders on older cards. Allow a cold cache.
    limit=900 if args[:2]==("models","load") else 150
    with subprocess.Popen([mag,*args,"--json"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=db.HIDE) as proc:
        try:
            stdout,stderr=proc.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            try:
                for child in psutil.Process(proc.pid).children(recursive=True):
                    try:child.terminate()
                    except psutil.Error:pass
            except psutil.Error:pass
            proc.kill()
            raise TimeoutError("Magnitude timed out during "+" ".join(args[:2])+". Check Vulkan support and the runtime log.")
        cp=subprocess.CompletedProcess(args,proc.returncode,stdout,stderr)
    if cp.returncode:raise ValueError((cp.stderr or cp.stdout).decode("utf8","replace")[:240])
    return json.loads(cp.stdout)

def verify(model):
    target=path(model)
    if not target.is_file():raise ValueError("Install this GGUF first.")
    stamp=db.get("weights",model,{})
    if stamp.get("mtime")!=target.stat().st_mtime_ns or stamp.get("sha256")!=CATALOG[model][4]:
        if db.fingerprint(target)!=CATALOG[model][4]:raise ValueError("Weight checksum mismatch")
        db.save("weights",model,dict(mtime=target.stat().st_mtime_ns,sha256=CATALOG[model][4]))
    return target

def worker(root,target,alias):
    return [str(root/"llama-server.exe"),"-m",str(target),"-t","3","-c","2048","-np","1","--host","127.0.0.1","--offline","--no-webui","--reasoning","off","--alias",alias,"--port"]

def get_json(route):
    with urllib.request.urlopen(route,timeout=2) as r:return json.load(r)

def start(provider,model):
    global process,active,url,alias
    with lock:
        if process and process.poll() is None and active==(provider,model):return url
        same=provider==SWAP and process and process.poll() is None and active and active[0]==SWAP
        if not same:close()
        last_error.pop(provider,None)
        try:
            if not installed(provider):raise ValueError("Install or repair this runtime first.")
            need=1.4 if provider==AIR else (.88+CATALOG[model][3]/db.GB)
            if same:need=max(1.1,need-CATALOG[active[1]][3]/db.GB)
            if psutil.virtual_memory().available/db.GB<need:raise ValueError("Free at least %.1f GiB of RAM or choose a smaller model."%need)
            root=db.APP/("Vulkan" if provider==GPU else "Inference")
            port=freeport()
            alias="editor"
            if provider==AIR:
                if model!=AIRMODEL:raise ValueError("Choose the installed SmolLM2 weights.")
                port=ENDPOINTS["AirLLM bridge"][0]
                cmd=[air/"air/Scripts/python.exe","-B","-u",db.APP/"api/air_bridge.py",air/"AirWeights",str(port)]
                alias=AIRMODEL
            else:
                target=verify(model)
                if provider==MAG:
                    port=ENDPOINTS["Magnitude"][0]
                    cmd=[mag,"serve"]
                elif provider==SWAP:
                    config=db.ROOT/"Cache/llama-swap.yaml"
                    choices={}
                    for c in catalog():
                        if c["installed"] and c["memory"]<=psutil.virtual_memory().total/db.GB:
                            t=verify(c["name"])
                            key="fuzzle"+str(list(CATALOG).index(c["name"]))
                            choices[key]={"cmd":subprocess.list2cmdline(worker(root,t,key)+["$"+"{PORT}"]).replace("\\","/"),"ttl":75}
                    alias="fuzzle"+str(list(CATALOG).index(model))
                    if same and any(i["id"]==alias for i in get_json(url+"/v1/models")["data"]):active=(provider,model);return url
                    if same:close()
                    db.write(config,{"healthCheckTimeout":120,"startPort":freeport(),"models":choices,"groups":{"studio":{"swap":True,"exclusive":True,"members":list(choices)}}})
                    cmd=[root/"llama-swap.exe","-config",config,"-listen","127.0.0.1:"+str(port)]
                else:
                    cmd=worker(root,target,alias)+[str(port)]
                    if provider==GPU:
                        info=subprocess.run(["nvidia-smi","--query-gpu=memory.free","--format=csv,noheader,nounits"],capture_output=True,creationflags=db.HIDE,timeout=6)
                        if not info.stdout or int(info.stdout.splitlines()[0])<target.stat().st_size/2**20+480:raise ValueError("Insufficient free NVIDIA VRAM for offload.")
                        cmd+=["--device","Vulkan0","-ngl","99","-b","128","-ub","64"]
            if provider in (MAG,AIR):
                with socket.socket() as sock:
                    try:sock.bind(("127.0.0.1",port))
                    except OSError:raise ValueError("Port is already in use. Choose the existing local service.")
            url=endpoint("Magnitude") if provider==MAG else "http://127.0.0.1:"+str(port)
            with (db.ROOT/"Reports/inference.log").open("ab") as out:
                out.write(("\n"+time.ctime()+" "+provider+" "+model+"\n").encode());out.flush()
                process=subprocess.Popen(cmd,creationflags=db.HIDE,cwd=root,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
            for _ in range(420):
                if process.poll()!=None:raise ValueError("Runtime exited. Check the inference log.")
                try:models=get_json(url+"/v1/models")["data"];break
                except (OSError,ValueError):time.sleep(.35)
            else:raise TimeoutError("Model startup timed out.")
            if provider==MAG:
                for _ in range(5):
                    md=cli("models","list")
                    records=md["models"]
                    if md.get("preparation",{}).get("discovery",{}).get("complete"):break
                    time.sleep(2)
                db.write(db.ROOT/"Reports/magnitude-models.json",[dict(id=m.get("modelId"),source=m.get("origin",{}).get("source",{}).get("path","")) for m in records])
                def find(records):
                    for m in records:
                        path=m.get("origin",{}).get("source",{}).get("path","")
                        if path and (Path(path)/target.name).is_file() and target.samefile(Path(path)/target.name) and target.stem.lower().replace(".","-") in m["modelId"].lower().replace(".","-").replace("-instruct-q8_0","-q8_0").replace("-instruct-q4_k_m","-q4_k_m"):return m["modelId"]
                ident=find(records)
                if not ident:
                    cli("models","folders","add",str(db.ROOT/"Models"))
                    time.sleep(2)
                    ident=find(cli("models","list")["models"])
                if not ident:raise ValueError("Magnitude did not list these weights on this device.")
                cli("models","load",ident)
                models=get_json(url+"/v1/models")["data"]
                if not models:raise ValueError("Magnitude could not activate this model.")
                alias=next((i["id"] for i in models if i["id"]==ident),models[0]["id"] if len(models)==1 else None)
                if not alias:raise ValueError("Magnitude returned a different model.")
            active=(provider,model)
            return url
        except Exception as e:
            last_error[provider]=str(e)[:230]
            close()
            raise

