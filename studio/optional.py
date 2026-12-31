"""Stage the official Kilo Windows CLI and Vulkan engine using pinned upstream archives."""
import base64, hashlib, tarfile, urllib.request, zipfile, shutil
from pathlib import Path
here=Path(__file__).resolve().parent
top=here.parent.parent
kit=top/'kit'
def fetch(name,url,sha):
    target=top/'inputs'/name
    target.parent.mkdir(exist_ok=True)
    if not target.exists():urllib.request.urlretrieve(url,target)
    with target.open("rb") as f:
        digest=hashlib.file_digest(f,'sha512' if sha.startswith('sha512-') else 'sha256')
    actual='sha512-'+base64.b64encode(digest.digest()).decode() if sha.startswith('sha512-') else digest.hexdigest()
    if actual!=sha:raise ValueError("Upstream digest mismatch: "+name)
    return target
k=kit/'Kilo'
k.mkdir(exist_ok=True); (kit/'Licenses').mkdir(exist_ok=True)
for name,digest in [('cli-windows-x64-baseline','sha512-3AFeXN9tVyrLN34Ly2AwISfefpjoTvL0gUSmq9A1sVDtHCYWcbHrdwhWZA4BKjtKIsZU8Z2xE/CShKeACBb28w=='),('cli','sha512-7Q2tfZfJoqrW2VcN7SdRTEO76z/n1qJYEtJKP5s4jH66YX5/ovp5e2v72JTgPBk0Hk0hyAVI8PAWrV+gMfgOVQ==')]:
    t=fetch(name+'.tgz','https://registry.npmjs.org/@kilocode/'+name+'/-/'+name+'-7.8.40.tgz',digest)
    with tarfile.open(t) as tar:
        if name=='cli':
            (kit/'Licenses/Kilo.txt').write_bytes(tar.extractfile('package/LICENSE').read())
        else:
            for x in tar:
                if x.isfile() and (x.name in ('package/bin/kilo.exe','package/bin/kilo-sandbox-mutation-worker.js') or x.name.startswith('package/bin/tree-sitter/')):
                    out=k/x.name[len('package/bin/'):]
                    if not out.resolve().is_relative_to(k.resolve()):raise ValueError("Invalid archive path")
                    out.parent.mkdir(exist_ok=True,parents=True)
                    with out.open('wb') as w:shutil.copyfileobj(tar.extractfile(x),w)
shutil.copy(here/'ui/app/opencut/LICENSE',kit/'Licenses/OpenCut.txt')
v=kit/'Vulkan';v.mkdir(exist_ok=True)
a=fetch("gpu.zip","https://github.com/ggml-org/llama.cpp/releases/download/b13852/llama-b13852-bin-win-vulkan-x64.zip","be9ab01bd55391629e8632b16af314a043e6b228c8ede02118f3bea07b31cdf9")
with zipfile.ZipFile(a) as z:
    for name in z.namelist():
        n=Path(name).name
        if (n.endswith('.dll') and n.startswith(('ggml','llama-server'))) or n in ['LICENSE-LLVM-OpenMP','libomp.dll','mtmd.dll','llama-common.dll','llama.dll','llama-server.exe']:
            (v/n).write_bytes(z.read(name))
print('Kilo CLI and Vulkan staged.')
