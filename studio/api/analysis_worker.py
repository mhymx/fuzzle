"""Short-lived GPU process. Reuse the station's word and channel timing."""

from pathlib import Path
import os, sys, json, subprocess, time
import numpy as np
from speech_blocks import blocks, channel, assign_channels, language_code


def transcribe(path, device, lang, beam, threads, out):
    if device == "cuda" and os.getenv("CUDA_LIB"):
        dll = os.environ["CUDA_LIB"]
        os.environ["PATH"] = dll + ";" + os.environ["PATH"]
        sys.cuda_handle = os.add_dll_directory(dll)
    start = time.perf_counter()
    from faster_whisper import WhisperModel

    model = WhisperModel(
        str(APP / "Models/small"),
        device=device,
        local_files_only=True,
        compute_type="int8_float16" if device == "cuda" else "int8",
        cpu_threads=int(threads),
        num_workers=1,
    )
    ready = time.perf_counter()
    segments = []
    lang = language_code(lang)
    detected = lang
    with subprocess.Popen(
        [
            str(APP / "bin/ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-threads",
            "2",
            *SEEK,
            "-i",
            path,
            "-vn",
            "-ar",
            "16000",
            "-ac",
            "2",
            "-f",
            "s16le",
            "pipe:1",
        ],
        stdout=subprocess.PIPE,
        creationflags=0x08000000,
    ) as proc:
        for off, pcm in blocks(proc.stdout, 90):
            if abs(pcm).max() < 0.0003:
                continue
            parts, info = model.transcribe(
                pcm.mean(axis=1),
                beam_size=int(beam),
                language=lang,
                word_timestamps=True,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            detected = detected or info.language
            for part in parts:
                words = [
                    dict(
                        word=w.word.strip(),
                        start=round(off + w.start, 3),
                        end=round(off + w.end, 3),
                        probability=round(w.probability, 3),
                        _channel=channel(pcm, w.start, w.end),
                    )
                    for w in part.words or []
                    if w.word.strip() and w.end > w.start
                ]
                # Strong stereo separation in interviews can still include audible crossfeed.
                for word in words:
                    piece=pcm[max(0,int((word["start"]-off)*16000)):int((word["end"]-off)*16000)]
                    if len(piece)>480:
                        power=np.mean(piece**2,axis=0)
                        if max(power)>.00002 and max(power)>25*min(power):
                            word["_channel"]="Left" if power[0]>power[1] else "Right"
                if words:
                    segments.append(
                        dict(
                            text=part.text.strip(),
                            start=words[0]["start"],
                            end=words[-1]["end"],
                            words=words,
                        )
                    )
        if proc.wait():
            raise ValueError("Audio decoder stopped")
    allwords=[x for t in segments for x in t["words"]]
    for i,x in enumerate(allwords):
        if not x.get("_channel"):
            prev=allwords[i-1].get("_channel") if i else None
            after=next((z["_channel"] for z in allwords[i+1:i+4] if z.get("_channel")),None)
            if prev==after or not prev:x["_channel"]=after
    assign_channels(segments)
    Path(out).write_text(
        json.dumps(
            dict(
                segments=segments,
                language=detected,
                device=device,
                load=round(ready - start, 2),
                seconds=round(time.perf_counter() - start, 2),
            )
        )
    )


def signals(path, length, has_audio, out):
    import cv2

    cv2.setNumThreads(1)
    step = max(1, int(float(length) / 700))
    face = cv2.CascadeClassifier(str(APP / "Models/face.xml"))
    prev = None
    points = []

    def decode(args, n):
        with subprocess.Popen(
            [
                str(APP / "bin/ffmpeg"),
                "-v",
                "error",
                "-nostdin",
                "-threads",
                "2",
                *SEEK,
                "-i",
                path,
                *args,
                "pipe:1",
            ],
            stdout=subprocess.PIPE,
            creationflags=0x08000000,
        ) as p:
            while data := p.stdout.read(n):
                yield data
            if p.wait():
                raise ValueError("Unable to analyze this stream")

    for i, frame in enumerate(
        decode(
            [
                "-an",
                "-vf",
                f"fps=1/{step}:round=up,scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2",
                "-pix_fmt",
                "gray",
                "-f",
                "rawvideo",
            ],
            57600,
        )
    ):
        im = np.frombuffer(frame, dtype=np.uint8).reshape(180, 320)
        change = 0 if prev is None else float(cv2.absdiff(im, prev).mean())
        prev = im
        faces = face.detectMultiScale(im, 1.15, 5, minSize=(20, 20))
        points.append(
            dict(
                at=i * step,
                delta=round(change, 1),
                faces=[
                    round((x + w / 2) / 320, 3)
                    for x, y, w, h in sorted(faces, key=lambda r: -r[2])
                ],
            )
        )
    energy = []
    if has_audio == "1":
        for raw in decode(["-vn", "-ac", "1", "-ar", "8000", "-f", "s16le"], 4000):
            energy.append(
                round(
                    float(
                        np.sqrt(
                            np.mean(
                                (
                                    np.frombuffer(raw, dtype="<i2").astype("float32")
                                    / 32768
                                )
                                ** 2
                            )
                        )
                    ),
                    4,
                )
            )
    Path(out).write_text(json.dumps(dict(points=points, energy=energy)))


if __name__ == "__main__":
    SEEK=[]
    if os.environ.get("FUZZLE_RANGE"):
        a,b=map(float,os.environ["FUZZLE_RANGE"].split(","))
        SEEK=["-ss",str(a),"-t",str(b-a)]
    APP = Path(__file__).resolve().parents[1]
    (signals if sys.argv[1] == "signals" else transcribe)(*sys.argv[2:])
