"""One SQLite writer per transaction. Only jobs created here own scratch directories."""

import os, shutil, sqlite3, re, json, time, hashlib, threading, ctypes, uuid, subprocess
from pathlib import Path
from contextlib import contextmanager

APP = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("FUZZLE_HOME", APP.parent)).resolve()
GB = 1024**3
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOCK = threading.RLock()


def load(path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf8")
    os.replace(tmp, path)


def volume(p):
    serial = ctypes.c_uint32()
    if not ctypes.windll.kernel32.GetVolumeInformationW(
        str(Path(p).anchor), None, 0, ctypes.byref(serial), None, None, None, 0
    ):
        raise OSError("Reconnect the original drive.")
    return str(serial.value)


def slug(s, n=44):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", str(s))
    s = " ".join(s.split())[:n].strip(" .") or "Untitled"
    return "_" + s if re.match(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", s, re.I) else s


def cleanpath(p):
    p = Path(p)
    if not re.match(r"^[a-zA-Z]:[\\/]", str(p)) or ".." in p.parts:
        raise ValueError("Choose an absolute folder on a local drive.")
    for item in [p, *p.parents]:
        if item.exists() and item.lstat().st_file_attributes & 1024:
            raise ValueError("Choose a folder without links or junctions.")
    return p


def fingerprint(p, check=lambda: None):
    h = hashlib.sha256()
    with p.open("rb") as f:
        while data := f.read(4 * 1024**2):
            check()
            h.update(data)
    return h.hexdigest()


def configure():
    global ROOT, DB, serial
    meta = load(HOME / "location.json", {})
    ROOT = cleanpath(meta.get("primary", str(HOME)))
    serial = meta.get("serial") or volume(ROOT)
    guard()
    for d in (
        "Library/Sources",
        "Library/Projects",
        "Library/Collections",
        "Exports",
        "Models",
        "Cache",
        "Reports",
        "Backups",
    ):
        cleanpath(ROOT / d).mkdir(exist_ok=True, parents=True)
    if not meta:
        write(HOME / "location.json", dict(primary=str(ROOT), serial=serial))
    DB = ROOT / "Library/studio.sqlite3"
    with connect() as c:
        c.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS items(kind TEXT,id TEXT,data TEXT,changed REAL,PRIMARY KEY(kind,id));
        CREATE INDEX IF NOT EXISTS bytime ON items(kind,changed DESC);""")
    if not get("prefs", "user"):
        s = load(HOME / "setup.json", {})
        if s.get("assistant") and s.get("mode") != "Off":
            try:
                s["volume"] = volume(cleanpath(s["assistant"]))
            except OSError:
                s.update(mode="Off")
        save("prefs", "user", s)
    for base in [ROOT / "Cache"]:
        try:
            cleanup(base)
        except (ValueError, OSError):
            pass


def guard(size=0):
    if volume(ROOT) != serial:
        raise OSError("Primary drive changed. Reconnect your library.")
    if shutil.disk_usage(ROOT.anchor).free < size + 256 * 1024**2:
        raise OSError("Free space on primary before continuing.")


@contextmanager
def connect():
    if volume(ROOT) != serial:
        raise OSError("Reconnect primary library")
    c = sqlite3.connect(DB, timeout=10)
    try:
        with c:
            yield c
    finally:
        c.close()


def get(kind, i, default=None):
    with connect() as c:
        row = c.execute(
            "SELECT data FROM items WHERE kind=? AND id=?", (kind, i)
        ).fetchone()
        return json.loads(row[0]) if row else default


def items(kind, limit=10000):
    with connect() as c:
        return [
            json.loads(r[0])
            for r in c.execute(
                "SELECT data FROM items WHERE kind=? ORDER BY changed DESC LIMIT ?",
                (kind, limit),
            )
        ]


def save(kind, i, x):
    with LOCK, connect() as c:
        c.execute(
            "INSERT OR REPLACE INTO items VALUES (?,?,?,?)",
            (kind, i, json.dumps(x), time.time()),
        )
    return x


def prefs():
    return get("prefs", "user", {})


def project(i):
    p = get("project", i)
    if not p:
        raise ValueError("Open a project first.")
    return p


def folder(p):
    return ROOT / "Library/Projects" / p["folder"]


def update(p):
    write(folder(p) / "project.json", p)
    return save("project", p["id"], p)


def drive_budget(path):
    total, _, free = shutil.disk_usage(Path(path).anchor)
    reserve = max(20 * GB, total // 10)
    return dict(
        total=total,
        free=free,
        reserve=reserve,
        cap=max(0, min(8 * GB, free // 20, free - reserve)),
    )


def scratch_area(s):
    if not s.get("assistant") or s.get("mode") not in ("Auto", "Custom"):
        return
    a = cleanpath(s["assistant"])
    if volume(a) != str(s.get("volume")):
        raise OSError("Assistant volume changed")
    return cleanpath(a / "FuzzleClips-Scratch")


def size(d):
    return (
        sum(
            f.stat().st_size for f in d.rglob("*") if f.is_file() and not f.is_symlink()
        )
        if d.exists()
        else 0
    )


def owned(d):
    if not d or not d.exists():
        return []
    return [
        f
        for f in d.iterdir()
        if re.fullmatch("job-[a-f0-9]{32}", f.name)
        and f.is_dir()
        and cleanpath(f)
        and cleanpath(f / ".owner").is_file()
        and (f / ".owner").read_text() == "FuzzleClips-v2"
    ]


active = set()


def cleanup(d):
    with LOCK:
        for f in owned(d):
            if f in active:
                continue
            files = list(f.iterdir())
            if all(
                cleanpath(t).is_file()
                and t.name in (".owner", "audio.wav", "speech.json", "points.json")
                for t in files
            ):
                for t in files:
                    t.unlink()
                f.rmdir()


@contextmanager
def scratch(required, s, contended=False, primary=False):
    with LOCK:
        target = ROOT / "Cache"
        try:
            a = None if primary else scratch_area(s)
            if a and (
                s["mode"] == "Custom"
                or contended
                or shutil.disk_usage(ROOT).free < required + GB
            ):
                b = drive_budget(a)
                cap = int(float(s["cap"]) * GB)
                reserve = int(float(s["reserve"]) * GB)
                if required + size(a) < cap and b["free"] - required > reserve:
                    target = a
        except (OSError, KeyError, ValueError):
            pass
        if target == ROOT / "Cache":
            guard(required)
        temp = cleanpath(target / ("job-" + uuid.uuid4().hex))
        temp.mkdir(parents=True)
        (temp / ".owner").write_text("FuzzleClips-v2")
        active.add(temp)

    def check():
        if target != ROOT / "Cache":
            if (
                volume(target) != s["volume"]
                or shutil.disk_usage(target).free < int(float(s["reserve"]) * GB)
                or size(target) > cap
            ):
                raise OSError("Assistant unavailable or at budget")

    try:
        yield temp, check
    finally:
        with LOCK:
            active.discard(temp)
            try:
                cleanup(target)
            except (ValueError, OSError):
                pass


def relocate(new):
    dst = cleanpath(new)
    if dst.exists() and any(dst.iterdir()):
        raise ValueError("Select a new, empty library folder.")
    if ROOT == dst or ROOT in dst.parents:
        raise ValueError("Choose a folder outside your current library.")
    with LOCK:
        with connect() as c:
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        dirs = ["Library", "Exports", "Backups", "Reports", "Models"]
        if shutil.disk_usage(dst.anchor).free < sum(size(ROOT / d) for d in dirs) + GB:
            raise ValueError("Not enough free space.")
        dst.mkdir(parents=True, exist_ok=True)
        for d in dirs:
            for f in (ROOT / d).rglob("*"):
                if cleanpath(f).is_file() and not f.name.endswith(("-wal", "-shm")):
                    t = dst / f.relative_to(ROOT)
                    t.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copy2(f, t)
                    if fingerprint(f) != fingerprint(t):
                        raise OSError(
                            "Verification failed. Original library remains active."
                        )
        db = sqlite3.connect(dst / "Library/studio.sqlite3")
        with db:
            for k, i, data in db.execute("SELECT kind,id,data FROM items").fetchall():
                db.execute(
                    "UPDATE items SET data=? WHERE kind=? AND id=?",
                    (
                        data.replace(
                            json.dumps(str(ROOT))[1:-1] + "\\\\",
                            json.dumps(str(dst))[1:-1] + "\\\\",
                        ),
                        k,
                        i,
                    ),
                )
        db.close()
        write(HOME / "location.json", dict(primary=str(dst), serial=volume(dst)))
        configure()
