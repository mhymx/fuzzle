from pathlib import Path
import shutil, sys, json, zipfile, hashlib

HERE = Path(__file__).resolve().parent
build = HERE.parent.parent
kit = build / "kit"


def stage():
    shutil.copytree(HERE / "sounds", kit / "Sounds", dirs_exist_ok=True)
    shutil.copytree(
        HERE / "api",
        kit / "api",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    source = HERE.parent / "upstream" / "station_asr.py"
    if not source.exists():  # Full upstream checkouts keep the original backend tree.
        source = HERE.parent / "backend/src/media/station_asr.py"
    speech = source.read_text(encoding="utf8")
    (kit / "api/speech_blocks.py").write_text(
        "# Adapted from SupoClip station_asr.py, supplied under LICENSE\nRATE=16000\n"
        + speech[speech.index("def language_code") : speech.index("def enabled")]
        + speech[speech.index("def blocks") : speech.index("def transcriber")],
        encoding="utf8",
    )


def digest(f):
    with f.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()


def bundle(core=False):
    target = build / ("runtime.zip" if core else "payload.zip")
    if core:
        with target.open("wb") as f:
            f.truncate(2**21)
        data = {}
    else:
        shutil.copyfile(build / "runtime.zip", target)
        data = json.loads((build / "core.json").read_text())
    with zipfile.ZipFile(
        target, "a", compression=zipfile.ZIP_DEFLATED, compresslevel=2
    ) as z:
        for f in sorted(kit.rglob("*")):
            name = f.relative_to(kit).as_posix()
            if name.split("/")[0] not in {
                "runtime",
                "bin",
                "Models",
                "api",
                "web",
                "Licenses",
                "Notices.html",
                "FuzzleClips.exe",
                "LICENSE",
                "WebView2-License.txt",
                "WebView2Loader.dll",
                "Microsoft.Web.WebView2.Core.dll",
                "Microsoft.Web.WebView2.WinForms.dll",
                "Inference",
                "Vulkan",
                "Kilo",
                "Sounds",
                "Search",
            }:
                continue
            if not f.is_file() or "__pycache__" in name or f.suffix == ".pyc":
                continue
            if (name.split("/")[0] in ["runtime", "bin", "Models"]) != core:
                continue
            data[name] = [f.stat().st_size, digest(f)]
            z.write(
                f,
                name,
                compress_type=zipfile.ZIP_STORED
                if name.endswith("model.bin")
                else zipfile.ZIP_DEFLATED,
            )
        if not core:
            z.writestr("components.json", json.dumps(data))
    if core:
        (build / "core.json").write_text(json.dumps(data))
    else:
        stub = (build / "setup.exe").read_bytes()
        assert len(stub) < 2**21
        with target.open("r+b") as f:
            f.write(stub)
        dest = build / "dist/Fuzzle-2.1.0-x64.exe"
        target.replace(dest)
        (dest.parent / "components.json").write_text(json.dumps(data, indent=1))
        old=build/"baseline-components.json"
        if "--upgrade" in sys.argv and old.exists():
            baseline=json.loads(old.read_text())
            patch=dest.with_name("Fuzzle-Upgrade-2.1.0-x64.exe")
            with patch.open("wb") as z:
                z.write(stub)
                z.truncate(2**21)
            reuse=[]
            with zipfile.ZipFile(patch,"a",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for name,entry in data.items():
                    if entry==baseline.get(name):reuse.append(name)
                    else:z.write(kit/name,name)
                z.writestr("reused.json",json.dumps(reuse))
                z.writestr("components.json",json.dumps(data))
            (dest.parent/"Upgrade-SHA256.txt").write_text(digest(patch)+"  "+patch.name+"\n")
        (dest.parent / "SHA256SUMS.txt").write_text(
            digest(dest) + "  " + dest.name + "\n"
        )
    print(len(data), "files", sum(v[0] for v in data.values()), "bytes")


if __name__ == "__main__":
    stage()
    if "core" in sys.argv:
        bundle(True)
    if "package" in sys.argv:
        bundle()
