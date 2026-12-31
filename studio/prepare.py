"""Prepare a clean offline release kit. Run from the engineering root above source/."""
from pathlib import Path
import os, subprocess as sp, shutil, hashlib, json, urllib.request, zipfile
top=Path(__file__).resolve().parents[2]
os.chdir(top)
studio=top/'source/studio'
kit=top/'kit'
if kit.exists():raise SystemExit('Build in a clean engineering directory, separate from existing installations.')
assets=top/'inputs'
files=json.loads((studio/'inputs.json').read_text())
def get(name,url,checksum):
    p=top/'downloads'/name
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.is_file():
        with urllib.request.urlopen(url,timeout=90) as r,p.open('wb') as f:shutil.copyfileobj(r,f)
    with p.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest().lower()!=checksum.lower():raise RuntimeError('Checksum mismatch '+name)
    return p
for name,digest in files.items():
    f=assets/name
    if not f.is_file():raise SystemExit('Missing pinned input '+str(f))
    with f.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=digest:raise SystemExit('Verify '+str(f))
    (kit/name).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(f,kit/name)
py=get('py.zip','https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip','009D6BF7E3B2DDCA3D784FA09F90FE54336D5B60F0E0F305C37F400BF83CFD3B')
with zipfile.ZipFile(py) as z:z.extractall(kit/'runtime')
(kit/'runtime/python311._pth').write_text('python311.zip\n.\nLib/site-packages\n../api\nimport site\n',encoding='ascii')
sp.run(['uv','pip','install','--python','3.11','--target',kit/'runtime/Lib/site-packages','--no-deps','-r',studio/'requirements.lock'],check=True)
wv=get('wv.zip','https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.3537.50/microsoft.web.webview2.1.0.3537.50.nupkg','5EA526BBD728ADDA0DA4D31219267E96460494A427E4894C4E09D9F320F4B9AA')
with zipfile.ZipFile(wv) as z:
    for name in ['lib/net462/Microsoft.Web.WebView2.Core.dll','lib/net462/Microsoft.Web.WebView2.WinForms.dll','runtimes/win-x64/native/WebView2Loader.dll','LICENSE.txt']:
        (kit/('WebView2-License.txt' if name=='LICENSE.txt' else Path(name).name)).write_bytes(z.read(name))
ll=get('ll.zip','https://github.com/ggml-org/llama.cpp/releases/download/b13852/llama-b13852-bin-win-cpu-x64.zip','D3D98DDA9616EC12AE3DA1640E3B677A84C7945A8C1B79FCD5B937A61E8969D8')
swap=get('swap.zip','https://github.com/mostlygeek/llama-swap/releases/download/v287/llama-swap_287_windows_amd64.zip','F1CE350C8848E7D88C9437B1E6C5FDA0D9D0D71E989ED36254A4B99058BA14B5')
for f in (ll,swap):
    with zipfile.ZipFile(f) as z:
        for name in z.namelist():
            n=Path(name).name
            if n.startswith(('ggml','llama-server')) and n.endswith(('.dll','.exe')) or n in ['LICENSE-LLVM-OpenMP','libomp.dll','mtmd.dll','llama-common.dll','llama.dll','llama-swap.exe','LICENSE.md']:
                (kit/'Inference'/n).write_bytes(z.read(name))
shutil.copyfile(top/'source/LICENSE',kit/'LICENSE')
shutil.copyfile(studio/'notices.html',kit/'Notices.html')
os.environ['NEXT_TELEMETRY_DISABLED']='1'
ui=studio/'ui'
for cmd in [['npm.cmd','ci','--no-audit','--no-fund'],['npm.cmd','run','build']]:sp.run(cmd,cwd=ui,check=True)
shutil.copytree(ui/'out',kit/'web')
(kit/'Licenses').mkdir(exist_ok=True)
for n in ['react','react-dom','next','lucide-react','motion','framer-motion','motion-dom','motion-utils','scheduler','styled-jsx']:
    for l in (ui/'node_modules'/n).glob('LICENSE*'):shutil.copy(l,kit/'Licenses'/(n+'.txt'))
(top/'dist').mkdir(exist_ok=True)
sp.run(['pwsh','-NoProfile','-File',studio/'compile.ps1'],check=True)
sp.run(['python',studio/'optional.py'],check=True)
sp.run(['python',studio/'stage.py','core','package'],check=True)
sp.run([kit/'runtime/python.exe','-B',studio/'tests/test_local.py'],check=True)
