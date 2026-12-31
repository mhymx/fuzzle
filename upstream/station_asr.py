"""Windows station ASR. Isolate CUDA allocations, use only local model files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3] / ".station"
ASSETS = ROOT / "bench" / "asr"
RATE = 16000
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src import station_runtime as runtime
else:
    from .. import station_runtime as runtime


def language_code(value):
    value = (value or "").lower().strip().replace("-", "_").split("_")[0]
    if value in ("", "auto", "taglish", "mixed"):
        return None
    return "tl" if value in ("fil", "filipino", "tagalog") else value


def enabled(model_name):
    return runtime.ENABLED and model_name == "base"


def model_key(model_name):
    if not enabled(model_name):
        return model_name
    if runtime.settings()["asr"] == "base" or not (ASSETS / "small/model.bin").is_file():
        return "base"
    return "ct2-small-v1-b5" if runtime.profile() == "ultra" else "ct2-small-v1-b3"


def gpu_ready(sensors):
    return (not sensors.get("throttle") and (sensors.get("gpu_free_mb") or 0) >= 1250
            and (sensors.get("gpu_temp") or 90) < (76 if runtime.profile() == "eco" else 80)
            and (sensors.get("ram_free_mb") or 0) >= 1050)


def run(audio_path, model_name, language):
    sensors = runtime.snapshot()
    key = model_key(model_name)
    beam = 5 if key.endswith("b5") else 3
    name = "base" if key == "base" else "small"
    devices = ["cuda", "cpu"] if gpu_ready(sensors) else ["cpu"]
    threads = int(sensors.get("threads", 2))
    opts = dict(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TRANSFORMERS_OFFLINE="1",
                XDG_CACHE_HOME=str(ROOT / "cache"), NUMBA_CACHE_DIR=str(ASSETS / "cache"),
                OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads), OPENBLAS_NUM_THREADS="1")
    attempts = [(name, dev) for dev in devices]
    if name == "small":
        attempts.append(("base", "cpu"))
    for model, device in attempts:
        label = f"{model} {device}"
        runtime.note(f"ASR {label}, {threads} threads")
        start = time.monotonic()
        try:
            # Never pass command strings to a shell or include transcript text in logs.
            result = subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()), str(Path(audio_path).resolve()),
                 model, device, language or "", str(beam), str(threads)],
                capture_output=True, env={**os.environ, **opts}, timeout=8 * 3600,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode:
                runtime.note(f"ASR {label} exited {result.returncode}, trying local fallback")
                continue
            data = json.loads(result.stdout)
            data["station_model"] = key if model == "small" else "base"
            runtime.note(f"ASR {label} completed in {time.monotonic() - start:.1f}s")
            return data
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            runtime.note(f"ASR {label} {type(exc).__name__}, trying local fallback")
    raise RuntimeError("Local transcription failed. Check the recording, free RAM and station ASR files.")


def blocks(stream, seconds=180):
    """Stream stereo s16le, splitting near a quiet interval. Keep exact sample offsets."""
    import numpy as np
    length = 4 * RATE * seconds
    carry = b""
    pos = 0
    while True:
        raw = carry + stream.read(length - len(carry))
        if not raw:
            break
        pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768
        if len(raw) == length:
            # Quietest 200 ms in a six-second window. Leave a short tail buffered.
            samples = pcm[-8*RATE:-2*RATE].reshape(-1, RATE // 5, 2)
            cut = len(pcm) - 8*RATE + int(np.argmin((samples**2).mean(axis=(1, 2)))) * (RATE // 5) + RATE // 10
            carry = raw[4*cut:]
            pcm = pcm[:cut]
        else:
            carry = b""
        yield pos / RATE, pcm
        pos += len(pcm)
        if len(raw) < length:
            break


def channel(pcm, begin, end):
    """Report only a strongly isolated audio channel, never infer an identity."""
    import numpy as np
    piece = pcm[max(0, int(begin*RATE)):int(end*RATE)]
    if len(piece) < RATE // 10:
        return None
    energy = np.mean(piece**2, axis=0)
    if max(energy) < 0.0001 or max(energy) < 1000 * min(energy):
        return None
    return "Left" if energy[0] > energy[1] else "Right"


def assign_channels(segments):
    words = [w for s in segments for w in s["words"]]
    # Require both channels to carry independent turns. Avoid labelling centered,
    # one-sided, mono and ordinary stereo recordings.
    labels = [w.pop("_channel", None) for w in words]
    if (min(labels.count("Left"), labels.count("Right")) < 5
            or labels.count(None) > len(words) * 0.20):
        return
    for w, label in zip(words, labels):
        w["speaker"] = label
    for s in segments:
        sides = {w["speaker"] for w in s["words"]}
        if len(sides) == 1:
            s["speaker"] = sides.pop()


def transcriber(name, device, language, beam, threads):
    if name == "base":
        import whisper
        import torch
        torch.set_num_threads(threads)
        model = whisper.load_model(str(ROOT / "cache/whisper/base.pt"), device=device)

        def decode(samples):
            result = model.transcribe(samples, language=language, word_timestamps=True,
                                      fp16=device == "cuda", task="transcribe")
            return result["segments"], result["language"]
    else:
        sys.path.insert(0, str(ASSETS / "lib"))
        if device == "cuda":
            lib = ROOT.parent / "backend/.venv/Lib/site-packages/torch/lib"
            os.environ["PATH"] = str(lib) + os.pathsep + os.environ["PATH"]
            # Keep this directory registered for delayed CUDA DLL loads in the child.
            if hasattr(os, "add_dll_directory"):
                sys._station_cuda_directory = os.add_dll_directory(str(lib))
        from faster_whisper import WhisperModel
        model = WhisperModel(str(ASSETS / "small"), device=device, local_files_only=True,
                             compute_type="int8_float16" if device == "cuda" else "int8",
                             cpu_threads=threads, num_workers=1)

        def decode(samples):
            segments, meta = model.transcribe(samples, language=language, word_timestamps=True,
                                              beam_size=beam, vad_filter=True, task="transcribe")
            return [dict(text=s.text, start=s.start, end=s.end,
                         words=[vars(w) for w in s.words or []]) for s in segments], meta.language
    return decode


def recognize(path, name, device, language, beam, threads):
    decode = transcriber(name, device, language, beam, threads)
    command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-i", path,
               "-vn", "-ar", str(RATE), "-ac", "2", "-f", "s16le", "pipe:1"]
    segments = []
    detected = language
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            for offset, pcm in blocks(proc.stdout):
                if offset:
                    for _ in range(120):
                        sensors = runtime.snapshot()
                        if (not sensors.get("throttle") and (sensors.get("gpu_temp") or 0) < 80
                                and sensors.get("ram_free_mb", 1024) >= 650):
                            break
                        time.sleep(5)
                    else:
                        raise RuntimeError("ASR paused under sustained resource pressure")
                if abs(pcm).max() < 0.0001:
                    continue
                raw, lang = decode(pcm.mean(axis=1))
                for s in raw:
                    words = []
                    for w in s.get("words") or ():
                        start, end = float(w["start"]), float(w["end"])
                        words.append(dict(word=w["word"], start=float(start+offset), end=float(end+offset),
                                          probability=float(w.get("probability", 1)),
                                          _channel=channel(pcm, start, end)))
                    if words:
                        detected = detected or lang
                        segments.append(dict(text=s["text"], start=float(s["start"]+offset),
                                             end=float(s["end"]+offset), words=words))
            if proc.wait():
                raise ValueError("FFmpeg could not decode the audio")
        finally:
            if proc.poll() is None:
                proc.kill()
    assign_channels(segments)
    return dict(segments=segments, language=detected, text="".join(s["text"] for s in segments))


if __name__ == "__main__":
    path, name, device, language, beam, threads = sys.argv[1:]
    print(json.dumps(recognize(path, name, device, language or None, int(beam), int(threads)),
                     ensure_ascii=True, allow_nan=False))
