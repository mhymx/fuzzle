import { Shelf, Tracks } from "./workbench";
import { ImportText } from "./library";
import { WandSparkles } from "lucide-react";
import { Sequence } from "./sequence";
import React, { useState, useEffect, useRef } from "react";
import {
  Play,
  Pause,
  Download,
  Undo2,
  Redo2,
  Scissors,
  Plus,
  Film,
  Check,
  FolderOpen,
  Save,
  SkipBack,
  SkipForward,
  MonitorPlay,
  ChevronLeft,
} from "lucide-react";
import {
  api,
  media,
  choose,
  toast,
  Obj,
  Toggle,
  Select,
  Row,
  time,
  Field,
} from "./client";
export function Editor({
  p,
  id,
  queue,
  go,
  data,
  openClip,
  watch,
  autoControls,
}: any) {
  const [c, set] = useState<Obj>(),
    [pane, showPane] = useState("Cuts"),
    [cut, pick] = useState(0),
    [art, selectGraphic] = useState(0),
    [analysis, A] = useState<Obj>({}),
    [at, T] = useState(0),
    [past, P] = useState<Obj[]>([]),
    [future, F] = useState<Obj[]>([]),
    [tab, view] = useState("Frame"),
    [zoom, Z] = useState(1),
    [safe, S] = useState(false),
    [playing, run] = useState(false),
    [script, write] = useState(""),
    [speed, rate] = useState(0),
    [voice, V] = useState<Obj>(),
    [proxy, low] = useState(!!p.proxy),
    [dirty, D] = useState(false),
    [busy, wait] = useState(false),
    [autoShow, showAuto] = useState(false),
    [find, Q] = useState("");
  const video = useRef<HTMLVideoElement>(null);
  const cue = useRef(-1);
  const draft = "edit-" + p.id + "-" + id;
  useEffect(() => {
    Promise.all([
      api("clip", { project: p.id, id, restore: true }),
      api("analysis", { id: p.id, clip: id }),
    ]).then(([x, a]) => {
      const local = localStorage.getItem(draft);
      let clip = local ? JSON.parse(local) : x;
      if (local || x.recovered) {
        toast("Recovered your last draft");
        D(true);
      }
      set(clip);
      if (clip.timeline) view("Sequence");
      A(a);
      T(clip.start);
    });
  }, [id]);
  function store(x: Obj) {
    D(true);
    set(x);
    const copy = { ...x, history: undefined };
    api("draft", { clip: copy });
    try {
      localStorage.setItem(draft, JSON.stringify(x));
    } catch {}
  }
  function edit(change: Obj) {
    if (!c) return;
    P([...past.slice(-29), c]);
    F([]);
    store({ ...c, ...change });
  }
  function undo() {
    if (c && past.length) {
      F([c, ...future]);
      store(past[past.length - 1]);
      P(past.slice(0, -1));
    }
  }
  function redo() {
    if (c && future.length) {
      P([...past, c]);
      store(future[0]);
      F(future.slice(1));
    }
  }
  async function save(variant = false, clip = c) {
    if (!clip) return;
    const x = await api("edit", { project: p.id, clip, variant });
    if (!variant) {
      localStorage.removeItem(draft);
      D(false);
      set(await api("clip", { project: p.id, id: clip.id }));
    }
    toast(variant ? "Variation saved" : "Version saved");
    return { ...clip, ...x };
  }
  useEffect(() => {
    function targetCue(e: any) {
      cue.current = e.detail;
    }
    function picked(e: any) {
      const op = e.detail.op,
        path = e.detail.paths?.[0],
        t = c?.timeline;
      if (!path) return;
      if (t && op === "sound" && t.cues.length >= 32)
        return toast("Use up to 32 cues per sequence.");
      if (t && op === "layer" && t.overlays.length >= 6)
        return toast("Use up to six media layers per sequence.");
      if (t && ["layer", "music", "sound"].includes(op)) {
        view("Sequence");
        showPane(op === "layer" ? "Layers" : "Cues");
        if (e.detail.paths.length > 1)
          toast("Added the first file. Drop one at a time.");
      }
      if (t && op === "music")
        return edit({
          timeline: { ...t, music: { path, gain: -15, duck: true } },
        });
      if (t && op === "layer" && t.overlays.length < 6)
        return edit({
          timeline: {
            ...t,
            overlays: [
              ...t.overlays,
              {
                path,
                title: path.split("\\").pop(),
                at,
                duration: 3,
                width: 38,
                x: 55,
                y: 35,
              },
            ],
          },
        });
      if (t && op === "sound" && t.cues.length < 32)
        return edit({
          timeline: {
            ...t,
            cues: [
              ...t.cues,
              {
                path,
                at,
                kind: "Imported audio",
                gain: -12,
                duration: 3,
                fade: 0.1,
                mute: false,
              },
            ],
          },
        });
      if (e.detail.op === "voice" && cue.current >= 0 && c?.timeline) {
        const t = c.timeline;
        edit({
          timeline: {
            ...t,
            cues: t.cues.map((o: Obj, j: number) =>
              j === cue.current
                ? {
                    ...o,
                    path: e.detail.paths[0],
                    asset: undefined,
                    pitch: 1,
                    kind: "Custom",
                  }
                : o,
            ),
          },
        });
        cue.current = -1;
        return;
      }
      if (e.detail.op === "broll" || e.detail.op === "voice")
        edit({ [e.detail.op]: e.detail.paths[0] });
    }
    function key(e: KeyboardEvent) {
      if ((e.target as HTMLElement)?.matches("input,textarea,select")) return;
      if (e.ctrlKey && e.key === "z") {
        e.preventDefault();
        undo();
      }
      if (e.ctrlKey && e.key === "y") redo();
      if (e.code === "Space") {
        e.preventDefault();
        play();
      }
    }
    window.addEventListener("pickcue", targetCue);
    window.addEventListener("picked", picked);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("pickcue", targetCue);
      window.removeEventListener("picked", picked);
      window.removeEventListener("keydown", key);
    };
  });
  function seek(v: number) {
    if (video.current) video.current.currentTime = v;
    T(v);
  }
  function play() {
    const v = video.current;
    if (v && c) {
      if (v.paused) {
        if (v.currentTime >= c.end - 0.02 || v.currentTime < c.start)
          seek(c.start);
        v.play().catch(() => toast("Build a proxy for unsupported video."));
      } else v.pause();
    }
  }
  if (!c) return <small>Opening the timeline…</small>;
  const words: Obj[] =
    c.words ||
    analysis.segments
      ?.filter((t: any) => t.end > c.start && t.start < c.end)
      .flatMap((t: any) => t.words) ||
    [];
  let peak = Math.max(0.002, ...(analysis.energy || []).slice(0, 40000));
  const waveform = Array.from(
    { length: Math.round(260 * zoom) },
    (_, i) =>
      analysis.energy?.[
        Math.floor((i * analysis.energy.length) / (260 * zoom))
      ] || 0,
  );
  const previews = data.previews.filter((x: any) => x.clip === c.id);
  const exportIt = async (kind: string) => {
    const clip = dirty ? await save() : c;
    if (clip)
      queue(kind, { clip: { ...clip, history: undefined }, project: p.id });
  };
  async function narrate(cloud = false) {
    if (
      cloud &&
      !confirm(
        "Send only the script to Gemini Flash-Lite TTS? About " +
          Math.ceil(script.length / 4) +
          " input tokens plus generated audio. Paid usage may apply. Check current pricing first.",
      )
    )
      return;
    const x = await api("voice", {
      script,
      speed,
      project: p.id,
      cloud,
      approved: cloud,
    });
    V(x);
    edit({ voice: x.path });
  }
  const t = c.timeline;
  const patch = (diff: Obj) => edit({ timeline: { ...t, ...diff } });
  function open(name: string) {
    view("Sequence");
    showPane(name);
  }
  function graphic(name: string, i: number) {
    const list = t.graphics || [];
    if (list.length >= 24) return toast("Use up to 24 layers.");
    patch({
      graphics: [
        ...list,
        {
          kind: "Text",
          text: name,
          at: Math.min(Math.max(c!.start, at), c!.end - 0.1),
          duration: 3,
          x: 50,
          y: [24, 72, 44, 40, 38, 74][i],
          width: [65, 50, 35, 78, 65, 67][i],
          angle: 0,
          alpha: 100,
          outline: 5,
          fill: [
            "#ffffff",
            "#ffffff",
            "#ffe164",
            "#62f1ff",
            "#ffffff",
            "#baff88",
          ][i],
          stroke: "#14171c",
          animation: ["Pop", "Fade", "Tilt", "Elastic", "Focus", "Slide left"][
            i
          ],
          font: [
            "Impact",
            "Segoe UI",
            "Arial Black",
            "Impact",
            "Verdana",
            "Bahnschrift",
          ][i],
        },
      ],
    });
    selectGraphic(list.length);
    open("Art");
  }
  const dur = p.duration,
    step =
      1 / (Number(p.rate.split("/")[0]) / Number(p.rate.split("/")[1]) || 30);
  return (
    <>
      <div className="heading">
        <div className="line">
          <button
            className="icon"
            title="Back to moments"
            onClick={() => go("Moments")}
          >
            <ChevronLeft />
          </button>
          <div>
            <h2>{p.title}</h2>
            <small>
              {dirty ? "Draft saved locally" : "Version " + c.revision} ·{" "}
              {time(c.end - c.start)} selected
            </small>
          </div>
        </div>
        <div className="line wrap">
          <button disabled={!past.length} title="Undo" onClick={undo}>
            <Undo2 />
          </button>
          <button disabled={!future.length} title="Redo" onClick={redo}>
            <Redo2 />
          </button>
          <button onClick={() => save()}>
            <Save />
            Save
          </button>
          <button onClick={() => exportIt("Preview")}>
            <MonitorPlay />
            Preview
          </button>
          <button className="primary" onClick={() => exportIt("Export")}>
            <Download />
            Export
          </button>
        </div>
      </div>
      <div className="toolbarMagic line wrap">
        <select
          aria-label="Switch clip"
          value={id}
          disabled={busy}
          onChange={(e) => openClip(p, { id: e.target.value })}
        >
          {p.clips.map((v: Obj, i: number) => (
            <option key={v.id} value={v.id}>
              Clip {i + 1} · {v.hook || time(v.start)}
            </option>
          ))}
        </select>
        <button
          className="primary"
          disabled={busy}
          title="Style the existing cut, add music and time effects to dialogue"
          onClick={async () => {
            wait(true);
            video.current?.pause();
            try {
              const next = await api("improve", { project: p.id, clip: c });
              edit(next);
              view("Sequence");
              toast(
                "Edit improved · Preview to hear the mix or Undo to restore",
              );
            } catch (e: any) {
              toast(e.message);
            } finally {
              wait(false);
            }
          }}
        >
          <WandSparkles />
          {busy ? "Styling…" : "Improve"}
        </button>
        <button onClick={() => showAuto(!autoShow)}>
          <Scissors />
          {autoShow ? "Close Auto clip" : "Auto clip"}
        </button>
        <small>Improve applies local styling and sound. Undo any time.</small>
      </div>
      {autoShow && autoControls}
      <DesktopReview
        c={c}
        words={words}
        edit={edit}
        remote={data.remote[0]}
        prefs={data.prefs}
        offline={data.prefs.profile === "Offline"}
      />
      <div className={t ? "editing pro" : "editing"}>
        {t && <Shelf {...{ t, patch, p, at, open, cut, pick, graphic }} />}
        <div>
          <div className="screen">
            <video
              style={{
                filter: !c.timeline
                  ? "none"
                  : c.timeline.style === "Mono"
                    ? "grayscale(" + c.timeline.intensity + "%)"
                    : c.timeline.style === "Warm"
                      ? "sepia(" + c.timeline.intensity * 0.36 + "%)"
                      : c.timeline.style === "Vivid"
                        ? "saturate(" +
                          (100 + c.timeline.intensity * 0.6) +
                          "%)"
                        : "none",
              }}
              ref={video}
              src={media(proxy && p.proxy ? "proxy" : "source", p.id)}
              preload="metadata"
              onLoadedMetadata={() => seek(t?.cuts?.[0]?.start ?? c.start)}
              onTimeUpdate={(e) => {
                let v = e.currentTarget;
                T(v.currentTime);
                if (v.currentTime >= c.end && !v.paused) {
                  v.pause();
                  seek(c.end);
                }
              }}
              onPlay={() => run(true)}
              onPause={() => run(false)}
              playsInline
            />
            {safe && <div className="safe">Safe area</div>}
            <div className="sourcepill">
              {proxy && p.proxy ? "720p proxy" : "Source"} · {p.width} ×{" "}
              {p.height}
            </div>
          </div>
          <section className="transport">
            <div className="between wrap">
              <div className="line">
                <button
                  title="Previous frame"
                  onClick={() => seek(Math.max(0, at - step))}
                >
                  <SkipBack />
                </button>
                <button onClick={play} title="Play or pause">
                  {playing ? <Pause /> : <Play />}
                </button>
                <button
                  title="Next frame"
                  onClick={() => seek(Math.min(dur, at + step))}
                >
                  <SkipForward />
                </button>
                <code>
                  {time(at)}.
                  {String(Math.floor(at * 100) % 100).padStart(2, "0")} /{" "}
                  {time(dur)}
                </code>
              </div>
              {!t && (
                <div className="line">
                  <button onClick={() => edit({ start: +at.toFixed(3) })}>
                    Set in
                  </button>
                  <button onClick={() => edit({ end: +at.toFixed(3) })}>
                    Set out
                  </button>
                </div>
              )}
            </div>
            <div className="timeline">
              <div style={{ width: zoom * 100 + "%" }}>
                <div className="wave">
                  {waveform.map((v, i) => (
                    <i
                      key={i}
                      style={{
                        height: Math.min(100, 4 + (v / peak) * 94) + "%",
                      }}
                    />
                  ))}
                </div>
                <div
                  className="selection"
                  style={{
                    left: (c.start / dur) * 100 + "%",
                    width: ((c.end - c.start) / dur) * 100 + "%",
                  }}
                />
                <input
                  aria-label="Seek footage"
                  type="range"
                  min={0}
                  max={dur}
                  step={0.001}
                  value={at}
                  onChange={(e) => seek(+e.target.value)}
                />
              </div>
            </div>
            <div className="between wrap">
              <div className="line">
                <label>
                  In{" "}
                  <input
                    type="number"
                    min={0}
                    max={c.end}
                    step={0.01}
                    value={c.start}
                    disabled={!!c.timeline}
                    onChange={(e) => edit({ start: +e.target.value })}
                  />
                </label>
                <label>
                  Out{" "}
                  <input
                    type="number"
                    min={c.start}
                    max={dur}
                    step={0.01}
                    value={c.end}
                    disabled={!!c.timeline}
                    onChange={(e) => edit({ end: +e.target.value })}
                  />
                </label>
                <button
                  disabled={!!c.timeline || at <= c.start || at >= c.end}
                  onClick={async () => {
                    await save(true, { ...c, start: at });
                    edit({ end: at });
                  }}
                >
                  <Scissors /> {c.timeline ? "Use Cuts" : "Split"}
                </button>
              </div>
              <input
                title="Timeline zoom"
                type="range"
                min={1}
                max={8}
                value={zoom}
                onChange={(e) => Z(+e.target.value)}
              />
            </div>
          </section>
          {previews.length > 0 && (
            <button className="wide" onClick={() => watch(previews[0], true)}>
              <Play />
              Watch rendered preview · v{previews[0].settings.revision}
            </button>
          )}
          <details open={!t}>
            <summary>Transcript · click to seek</summary>
            <section className="transcript">
              <input
                placeholder="Search within this recording"
                value={find}
                onChange={(e) => Q(e.target.value)}
              />
              {analysis.segments?.length ? (
                analysis.segments
                  .filter((t: any) =>
                    t.text.toLowerCase().includes(find.toLowerCase()),
                  )
                  .map((t: any, i: number) => (
                    <button
                      key={i}
                      className={at >= t.start && at < t.end ? "active" : ""}
                      onClick={() => seek(t.start)}
                    >
                      <code>{time(t.start)}</code>
                      {t.speaker && t.speaker + " · "}
                      {t.text}
                    </button>
                  ))
              ) : (
                <small>No speech detected.</small>
              )}
            </section>
          </details>
        </div>
        <section className="inspector" key={tab + pane}>
          <div className="segment">
            {(c.timeline
              ? ["Sequence", "Frame", "Text", "Audio", "Versions"]
              : ["Frame", "Text", "Audio", "Versions"]
            ).map((t) => (
              <button
                key={t}
                className={tab === t ? "active" : ""}
                onClick={() => view(t)}
              >
                {t}
              </button>
            ))}
          </div>
          {tab === "Sequence" && c.timeline && (
            <Sequence
              {...{
                c,
                edit,
                at,
                seek,
                p,
                analysis,
                words,
                data,
                art,
                selectGraphic,
              }}
              page={pane}
              view={showPane}
              selected={cut}
              setSel={pick}
            />
          )}
          {tab === "Frame" && (
            <>
              {!c.timeline && (
                <>
                  <Row name="Canvas">
                    <Select
                      items={["Original", "9:16", "1:1", "4:5", "16:9"]}
                      value={c.aspect}
                      set={(aspect) => edit({ aspect })}
                    />
                  </Row>
                  <Row name="Framing">
                    <Select
                      items={["Fit", "Track", "Crop", "Split"]}
                      value={c.frame}
                      set={(frame) => edit({ frame })}
                    />
                  </Row>
                  {["Track", "Crop"].includes(c.frame) && (
                    <Field
                      name="Focus"
                      value={c.focus}
                      set={(focus: number) => edit({ focus, frame: "Crop" })}
                    />
                  )}
                  <Row name="Safe area">
                    <Toggle label="Safe area" on={safe} set={S} />
                  </Row>
                  <Row name="Punch in & fade">
                    <Toggle
                      label="Punch in"
                      on={c.dynamic}
                      set={(dynamic) => edit({ dynamic })}
                    />
                  </Row>
                </>
              )}
              <Row name="Codec">
                <Select
                  items={["H.264", "HEVC", "AV1"]}
                  value={c.codec || "H.264"}
                  set={(codec) => edit({ codec })}
                />
              </Row>
              {!c.timeline && (
                <Row name="Frame rate">
                  <Select
                    items={["30 fps", "Source"]}
                    value={c.cadence ? "Source" : "30 fps"}
                    set={(v) => edit({ cadence: v === "Source" })}
                  />
                </Row>
              )}
              <Row name="Preview quality">
                {p.proxy ? (
                  <Toggle label="Proxy" on={proxy} set={low} />
                ) : (
                  <button onClick={() => queue("Proxy", { project: p.id })}>
                    Build proxy
                  </button>
                )}
              </Row>
              <h4>Cutaway · 4 seconds</h4>
              <small>
                {c.broll || "Only select footage you have permission to use."}
              </small>
              <div className="line">
                <button onClick={() => choose("broll")}>
                  <Film />
                  Choose B-roll
                </button>
                {c.broll && (
                  <button onClick={() => edit({ broll: "" })}>Remove</button>
                )}
              </div>
              {c.broll && (
                <Field
                  name="Start (s)"
                  value={c.placement ?? 1}
                  max={Math.floor(c.end - c.start)}
                  set={(placement: number) => edit({ placement })}
                />
              )}
              <small>
                Use Preview to check output framing, captions and effects.
              </small>
            </>
          )}
          {tab === "Text" && (
            <>
              <ImportText {...{ c, edit }} />
              <h4>Hook title</h4>
              <textarea
                aria-label="Hook title"
                value={c.hook}
                onChange={(e) => edit({ hook: e.target.value })}
              />
              {!c.timeline && (
                <>
                  <Row name="Show title">
                    <Toggle
                      label="Show title"
                      on={c.showHook}
                      set={(showHook) => edit({ showHook })}
                    />
                  </Row>
                  <Row name="Captions">
                    <Select
                      items={["Studio Mint", "Studio Ember", "Paper", "Off"]}
                      value={c.preset}
                      set={(preset) => edit({ preset })}
                    />
                  </Row>
                </>
              )}
              <h4>Words · start / end in seconds</h4>
              <div className="wordlist">
                {words.map((w, i) =>
                  w.end > c.start && w.start < c.end ? (
                    <div className="line" key={i}>
                      {c.timeline?.layout === "Interview" && (
                        <select
                          aria-label="Speaker"
                          value={w.speaker || "Left"}
                          onChange={(e) =>
                            edit({
                              words: words.map((a, k) =>
                                k === i ? { ...a, speaker: e.target.value } : a,
                              ),
                            })
                          }
                        >
                          <option value="Left">Host</option>
                          <option value="Right">Guest</option>
                          <option value="Third">Third</option>
                        </select>
                      )}
                      {["word", "start", "end"].map((k) => (
                        <input
                          key={k}
                          aria-label={k}
                          type={k === "word" ? "text" : "number"}
                          step=".01"
                          value={w[k]}
                          onFocus={() => seek(w.start)}
                          onChange={(e) =>
                            edit({
                              words: words.map((t, index) =>
                                index === i
                                  ? {
                                      ...t,
                                      [k]:
                                        k === "word"
                                          ? e.target.value
                                          : +e.target.value,
                                    }
                                  : t,
                              ),
                            })
                          }
                        />
                      ))}
                    </div>
                  ) : null,
                )}
              </div>
            </>
          )}
          {tab === "Audio" && (
            <>
              <Row name="Balance levels">
                <Toggle
                  label="Normalize"
                  on={c.normalize}
                  set={(normalize) => edit({ normalize })}
                />
              </Row>
              <h4>Narration</h4>
              <div className="line wrap">
                <small>Windows pacing</small>
                {[
                  ["Calm", -2],
                  ["Conversational", 0],
                  ["Energetic", 2],
                ].map(([label, n]) => (
                  <button
                    key={label}
                    className={speed === n ? "primary" : ""}
                    onClick={() => rate(Number(n))}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <textarea
                value={script}
                placeholder="Write or paste a script…"
                onChange={(e) => write(e.target.value)}
              />
              <Field
                name="Speech rate"
                min={-5}
                max={5}
                value={speed}
                set={rate}
              />
              <button disabled={!script} onClick={() => narrate()}>
                Generate Windows speech
              </button>
              {data.prefs.cloud && (
                <>
                  <a
                    target="_blank"
                    href="https://ai.google.dev/gemini-api/docs/pricing"
                  >
                    Review Gemini pricing
                  </a>
                  <button onClick={() => narrate(true)}>Gemini voice…</button>
                </>
              )}
              {voice && <audio controls src={media("voice", voice.id)} />}
              <button onClick={() => choose("voice")}>Use recording</button>
              {c.voice && (
                <>
                  <small>{c.voice}</small>
                  <Field
                    name="Start (s)"
                    max={Math.floor(c.end - c.start)}
                    value={c.voiceAt || 0}
                    set={(voiceAt: number) => edit({ voiceAt })}
                  />
                  <button onClick={() => edit({ voice: "" })}>
                    Remove narration
                  </button>
                </>
              )}
              <small>
                Original audio is ducked under narration. Source files remain
                unchanged.
              </small>
            </>
          )}
          {tab === "Versions" && (
            <>
              <button onClick={() => save(true)}>
                <Plus />
                Create variation
              </button>
              {c.history
                ?.slice()
                .reverse()
                .map((x: any) => (
                  <Row
                    key={x.revision}
                    name={"v" + x.revision + " · " + x.preset}
                    info={x.hook}
                  >
                    <button
                      onClick={() => edit({ ...x, revision: c.revision })}
                    >
                      Restore
                    </button>
                  </Row>
                ))}
              <h4>Extend selection to another moment</h4>
              {p.clips
                .filter((x: any) => x.id !== c.id)
                .map((x: any) => (
                  <Row key={x.id} name={x.hook}>
                    <button
                      onClick={() =>
                        edit({
                          start: Math.min(c.start, x.start),
                          end: Math.max(c.end, x.end),
                        })
                      }
                    >
                      Join span
                    </button>
                  </Row>
                ))}
            </>
          )}
        </section>
        {t && (
          <Tracks
            {...{
              t,
              patch,
              c,
              at,
              seek,
              cut,
              pick,
              open,
              selectGraphic,
              analysis,
            }}
          />
        )}
      </div>
    </>
  );
}

function DesktopReview({ c, words, edit, offline, remote, prefs }: any) {
  const offer =
    prefs.engine === "Kilo.ai" &&
    remote.authenticated &&
    remote.offers?.find((x: Obj) => x.id === prefs.model);
  const [sending, send] = useState(false);
  const [rows, list] = useState<Obj[]>([]),
    [id, pick] = useState(""),
    [note, read] = useState<Obj>(),
    [checking, setBusy] = useState(false);
  const r = c.ranking || {};
  const [sheet, setSheet] = useState<Obj>(),
    [building, build] = useState(false);
  const [only, screenOnly] = useState(
    c.timeline?.composition === "Corner camera",
  );
  const buildSheet = async () => {
    build(true);
    try {
      const x = await api("desktop-sheet", {
        project: c.timeline.sourceId,
        clip: c,
        screenOnly: only,
      });
      setSheet(x);
      writeBrief(
        "Inspect this contact sheet. Labels use source seconds. Describe the visible changes and pick up to four well-spaced moments for effects. Return JSON only with visual (a short description) and events (an array of objects with at in source seconds, kind Punch, Tag or Hold, and sound Impact, Whoosh, Pop or None). Do not use any tools or open other files.",
      );
    } finally {
      build(false);
    }
  };
  const apply = () => {
    try {
      const raw = note?.note || "";
      const result = JSON.parse(
        raw.slice(raw.indexOf("{"), raw.lastIndexOf("}") + 1),
      );
      const t = c.timeline;
      const events = (Array.isArray(result.events) ? result.events : [])
        .filter(
          (e: Obj) =>
            Number.isFinite(e.at) &&
            t.cuts.some((part: Obj) => part.start <= e.at && part.end > e.at) &&
            ["Punch", "Tag", "Hold"].includes(e.kind),
        )
        .slice(0, 5);
      if (!events.length)
        return toast("No compatible timed events inside this edit.");
      const cues = [...t.cues],
        fx = [...(t.fx || [])];
      for (const e of events) {
        if (e.kind === "Hold") continue;
        const w = words.reduce(
          (a: Obj, b: Obj) =>
            Math.abs(b.start - e.at) < Math.abs(a.start - e.at) ? b : a,
          { start: Infinity },
        );
        if (fx.length < 16 && !fx.some((x) => Math.abs(x.at - e.at) < 0.15))
          fx.push({
            kind: e.kind,
            at: e.at,
            text: w.word?.toUpperCase().slice(0, 22) || "",
            duration: 0.66,
          });
        if (
          cues.length < 20 &&
          ["Pop", "Impact", "Whoosh"].includes(e.sound) &&
          !cues.some((x) => Math.abs(x.at - e.at) < 0.15)
        )
          cues.push({
            at: e.at,
            kind: e.sound,
            gain: -21,
            duration: 0.3,
            fade: 0.15,
            mute: false,
          });
      }
      edit({
        timeline: {
          ...t,
          fx,
          cues,
          markers: Array.from(
            new Set([...t.markers, ...events.map((e: Obj) => e.at)]),
          ),
        },
        ranking: {
          provider: "Kilo Desktop",
          model: note?.model,
          reason: note?.note,
          visual: String(result.visual || "").slice(0, 180),
        },
      });
      toast("Added timed events. Check FX and Cues or undo.");
    } catch {
      toast(
        "Ask for JSON containing an events array. You can still attach the note.",
      );
    }
  };
  const [brief, writeBrief] = useState("");
  const prepare = () => {
    const parts = words
      .filter((w: Obj) => w.start >= c.start && w.end <= c.end)
      .slice(0, 270);
    const text = parts
      .map(
        (w: Obj, i: number) =>
          (i % 12 === 0 ? "\n[" + w.start.toFixed(1) + "s] " : "") + w.word,
      )
      .join(" ");
    writeBrief(
      "Suggest a short original headline and specific cut points for this " +
        (c.timeline?.layout || "video") +
        " clip. Preserve meaningful pauses and the payoff. Give editorial notes only. No tools or file access. Do not invent dialogue. Timestamps refer to the original recording.\n" +
        text,
    );
  };
  const load = async () => {
    setBusy(true);
    try {
      const items = await api("desktop-list", {});
      list(items);
      pick(items[0]?.id || "");
      read(undefined);
      if (!items.length) toast("No local sessions yet.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <details className="deskReview">
      <summary>
        Kilo Desktop review　·　{r.provider || "Local"}
        {r.model ? " / " + r.model : ""}
      </summary>
      {r.fallback && <p>{r.fallback}</p>}
      {r.reason && <p>{r.reason}</p>}
      <small>
        Review the brief before sharing. Desktop sends messages to the selected
        model. Exclude personal, confidential or sensitive material. Free NVIDIA
        access is for trial use.
      </small>
      <div className="line wrap">
        <button onClick={prepare}>Prepare brief</button>
        {c.timeline && (
          <button disabled={building} onClick={buildSheet}>
            {building ? "Sampling…" : "Make contact sheet"}
          </button>
        )}
        {c.timeline?.composition === "Corner camera" && (
          <label>
            <input
              type="checkbox"
              checked={only}
              onChange={(e) => {
                setSheet(undefined);
                screenOnly(e.target.checked);
              }}
            />
            Screen crop only
          </label>
        )}
        <button disabled={offline} onClick={() => choose("kilo-desktop")}>
          Open Kilo Desktop
        </button>
        <button disabled={checking || offline} onClick={load}>
          {checking ? "Checking…" : "Load local sessions"}
        </button>
      </div>
      {sheet && (
        <div className="deskSheet">
          <img alt="Local contact sheet" src={media("sheet", sheet.id)} />
          <div>
            <strong>{sheet.stamps.length} frames · stored locally</strong>
            <small>
              Review this image before sharing. In Desktop use + to attach it,
              then paste the brief. The text button below sends no images.
            </small>
            <button
              onClick={async () => {
                await navigator.clipboard.writeText(sheet.path);
                toast("Paste the path into Kilo’s Open dialog");
              }}
            >
              Copy image path
            </button>
            <button
              onClick={async () => {
                try {
                  const source = await fetch(media("sheet", sheet.id));
                  const bitmap = await createImageBitmap(await source.blob());
                  const canvas = document.createElement("canvas");
                  canvas.width = bitmap.width;
                  canvas.height = bitmap.height;
                  canvas.getContext("2d")!.drawImage(bitmap, 0, 0);
                  const png = await new Promise<Blob>((r) =>
                    canvas.toBlob((b) => r(b!), "image/png"),
                  );
                  await navigator.clipboard.write([
                    new ClipboardItem({ "image/png": png }),
                  ]);
                  toast("Paste the image into Kilo Desktop");
                } catch {
                  toast("Use Copy image path and the + button in Desktop.");
                }
              }}
            >
              Copy image
            </button>
          </div>
        </div>
      )}
      {r.visual && <p>{r.visual}</p>}
      {brief && (
        <>
          <textarea
            rows={5}
            maxLength={4000}
            disabled={sending}
            aria-label="Kilo brief"
            value={brief}
            onChange={(e) => writeBrief(e.target.value)}
          />
          <button
            onClick={async () => {
              await navigator.clipboard.writeText(brief);
              toast("Paste into your chosen Kilo session.");
            }}
          >
            Copy brief
          </button>
          {offer ? (
            <button
              className="primary"
              disabled={
                offline ||
                sending ||
                !brief.trim() ||
                brief.length > 4000 ||
                remote.status === "Rate-limited" ||
                remote.status === "Processing"
              }
              onClick={async () => {
                if (
                  !confirm(
                    "Send only the edited text above to " +
                      offer.label +
                      " through the Kilo client? A new session will be saved. No video, audio or images are attached. " +
                      (offer.paid
                        ? "Paid model. Charges apply at $" +
                          offer.input +
                          " input and $" +
                          offer.output +
                          " output per million tokens."
                        : "Free trial. The provider may retain data."),
                  )
                )
                  return;
                send(true);
                read(undefined);
                try {
                  read(
                    await api("desktop-send", {
                      brief,
                      model: offer.id,
                      approved: true,
                      paidApproved: !!offer.paid,
                    }),
                  );
                } catch {
                } finally {
                  send(false);
                }
              }}
            >
              {sending
                ? "Waiting for Kilo…"
                : "Send text via Kilo · " +
                  offer.label +
                  (offer.paid ? " · Paid" : " · Free")}
            </button>
          ) : (
            <small>
              Select Kilo and refresh models to send directly with the official
              client, or copy the brief into Desktop.
            </small>
          )}
        </>
      )}
      {rows.length > 0 && (
        <div className="line wrap">
          <select
            aria-label="Kilo session"
            value={id}
            onChange={(e) => {
              pick(e.target.value);
              read(undefined);
            }}
          >
            {rows.map((x) => (
              <option key={x.id} value={x.id}>
                {x.title}
              </option>
            ))}
          </select>
          <button
            onClick={async () =>
              read(await api("desktop-note", { session: id }))
            }
          >
            Read reply
          </button>
        </div>
      )}
      {note && (
        <>
          <p>{note.note}</p>
          {c.timeline && note.note.includes("events") && (
            <button className="primary" onClick={apply}>
              Apply timed FX
            </button>
          )}
          <button
            onClick={() => {
              edit({
                ranking: {
                  provider: "Kilo Desktop",
                  model: note.model,
                  mode: "Desktop editorial review",
                  reason: note.note,
                },
              });
              read(undefined);
              toast("Reply attached to the draft");
            }}
          >
            Attach to draft
          </button>
        </>
      )}
    </details>
  );
}
