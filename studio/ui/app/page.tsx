"use client";
import { Generation, Duration, Progress, defaults } from "./generation";
import React, { useState, useEffect, useRef } from "react";
import {
  House,
  LibraryBig,
  Clapperboard,
  ScissorsLineDashed,
  FolderOutput,
  SlidersHorizontal,
  Cpu,
  Palette,
  Settings as Gear,
  FolderOpen,
  Plus,
  ArrowRight,
  Link2,
  Import,
  Film,
  Heart,
  Search,
  ChevronRight,
  ArrowUpRight,
  Monitor,
  Activity,
  HardDrive,
  Clock3,
  Play,
  Pause,
  RotateCcw,
  X,
  CheckCircle2,
  ArrowDownToLine,
  ListVideo,
  PanelTop,
  Video,
  Folder,
  Menu,
  ShieldCheck,
  FileVideo,
  AudioLines,
  RefreshCw,
  ScanLine,
  WandSparkles,
} from "lucide-react";
import { motion, MotionConfig } from "motion/react";
import { Landscape } from "./landscape";
import { Settings, Models, Appearance } from "./preferences";
import { Editor } from "./editor";
import {
  api,
  media,
  native,
  choose,
  toast,
  Obj,
  Row,
  Select,
  Toggle,
  Empty,
  size,
  time,
  profiles,
} from "./client";
const pages = [
  "Home",
  "Library",
  "Moments",
  "Editor",
  "Exports",
  "Models",
  "Appearance",
  "Settings",
];
const icons = [
  House,
  LibraryBig,
  Clapperboard,
  ScissorsLineDashed,
  FolderOutput,
  Cpu,
  Palette,
  Gear,
];
function Jobs({ jobs, open, full }: any) {
  return (
    <>
      {jobs.map((j: any) => (
        <div className={"job " + j.state} key={j.id}>
          <div>
            <div className="line">
              <strong>{j.kind}</strong>
              <span className="truncate">{j.title}</span>
            </div>
            <small>
              {j.message}{j.momentCount ? " · "+j.momentCount+(j.momentCount===1?" moment":" moments") : ""}
              {j.seconds ? " · " + j.seconds + " s" : ""}
              {j.reused ? " · cached" : ""}
            </small>
            {j.state === "working" && <Progress job={j} />}
          </div>
          <div className="line">
            {j.state === "done" ? (
              <button onClick={() => open(j)}>
                <CheckCircle2 />
                View
              </button>
            ) : (
              <>
                {j.state === "queued" || j.state === "working" ? (
                  <button
                    aria-label="Pause job"
                    onClick={() => api("job", { id: j.id, state: "paused" })}
                  >
                    <Pause />
                  </button>
                ) : (
                  <button
                    onClick={() => api("job", { id: j.id, state: "queued" })}
                  >
                    <RotateCcw />
                    Retry
                  </button>
                )}
                {j.state !== "cancelled" && (
                  <button
                    aria-label="Cancel job"
                    onClick={() => api("job", { id: j.id, state: "cancelled" })}
                  >
                    <X />
                  </button>
                )}
              </>
            )}
          </div>
        </div>
      ))}
    </>
  );
}
function Discover({ p, queue, initial, s, remoteState }: any) {
  const [editing, E] = useState(
      initial || (p.duration <= 90 ? "Polish whole clip" : "Find highlights"),
    ),
    [count, C] = useState(3),
    [length, L] = useState(30),
    [start, A] = useState(0),
    [end, B] = useState(p.duration),
    [style, S] = useState("Best"),
    [prompt, P] = useState(""),
    [fresh, F] = useState(true),
    [stream, streamSet] = useState(false),
    [autoRoll, setAutoRoll] = useState(false),
    [settings, changeSettings] = useState<Obj>(defaults),
    [renderAll, setRenderAll] = useState(false),
    [layout, layoutSet] = useState(
      initial === "Find highlights" ? "Director" : "Standard",
    ),
    [finish, setFinish] = useState("Spotlight"),
    [tighten, setTighten] = useState(true),
    [frames, setFrames] = useState(false);
  const remote =
    ["Kilo.ai", "Custom endpoint"].includes(s.engine) &&
    s.profile !== "Offline";
  const kilo = s.engine === "Kilo.ai";
  const offer = remoteState?.offers?.find((x: any) => x.id === s.model);
  const includeFrames = frames && (!kilo || offer?.vision);
  useEffect(() => {
    try { changeSettings({...defaults,...JSON.parse(localStorage.getItem("clip-settings") || "{}")}); } catch {}
  }, []);
  function setSettings(x: Obj) {
    changeSettings(x);
    localStorage.setItem("clip-settings",JSON.stringify({...x,phrases:""}));
  }
  function auto() {
    if (remote && kilo && !offer) {
      toast("Refresh access in Models before using Kilo.");
      return;
    }
    const paidApproved = !!(
      remote &&
      kilo &&
      offer?.paid &&
      confirm(
        "Paid model · " +
          offer.label +
          " costs $" +
          offer.input +
          " input and $" +
          offer.output +
          " output per million tokens. Charge this single request to your Kilo account?",
      )
    );
    if (remote && kilo && offer?.paid && !paidApproved) return;
    const approved =
      remote &&
      confirm(
        "Send timestamped dialogue, audio peak times, your directions" +
          (includeFrames
            ? " and one contact sheet containing up to nine source frames, including on-screen text"
            : "") +
          " to " +
          (s.engine === "Kilo.ai"
            ? "Kilo.ai · " + offer.label + " via your signed-in CLI"
            : "the configured endpoint " + s.endpoint) +
          "? Only share authorized, non-sensitive material. Free NVIDIA endpoints are for trials. Providers may retain data. Kilo sessions can persist locally. Cancel to keep this job unsent.",
      );
    if (remote && !approved) return;
    queue("Auto Edit", {
      ...settings,
      durationMode: editing==="Find highlights" ? settings.durationMode : "Custom",
      renderAll: editing==="Find highlights" && renderAll,
      autoRoll,
      streamPreset: stream && layout === "Reaction" && finish === "Spotlight",
      finish: layout === "Standard" ? "Classic" : finish,
      tighten:
        layout !== "Standard" &&
        finish === "Spotlight" &&
        tighten &&
        editing !== "Polish whole clip",
      sheet: !!(approved && includeFrames),
      project: p.id,
      editing,
      count,
      length,
      start,
      end,
      style,
      prompt,
      fresh,
      layout,
      approved,
      consentFor: s.engine,
      paidApproved,
      approvedModel: s.model,
      approvedUrl: s.endpoint,
      frames: approved && includeFrames,
    });
  }
  return (
    <section className="discover">
      <div className="line wrap">
        <img className="smallcover" src={media("cover", p.id)} alt="" />
        <div className="grow">
          <h3>{p.title}</h3>
          <small>
            {time(p.duration)} · {p.width} × {p.height} · {size(p.size)} ·{" "}
            {p.audio ? p.audio.toUpperCase() : "Silent"}
          </small>
        </div>
        <Select
          items={["Polish whole clip", "Find highlights", "Range"]}
          value={editing}
          set={E}
        />
        <button className="primary" onClick={auto}>
          <WandSparkles />
          Auto Edit
        </button>
      </div>
      <div className="line wrap">
        <button
          aria-pressed={stream}
          className={stream ? "primary" : ""}
          title="One 60-second vertical highlight with timed effects, camera detection and ducked music"
          onClick={() => {
            if (stream) {
              streamSet(false);
              layoutSet("Standard");
              L(30);
              C(3);
              return;
            }
            streamSet(true);
            changeSettings(defaults);
            setRenderAll(false);
            layoutSet("Reaction");
            L(60);
            C(1);
            S("Best");
            E(p.duration <= 60 ? "Polish whole clip" : "Find highlights");
            setFinish("Spotlight");
            setTighten(true);
          }}
        >
          Stream reaction
        </button>
        <strong>Edit style</strong>
        <Select
          label="Edit style"
          value={layout}
          set={(value) => {
            streamSet(false);
            layoutSet(value);
            if (value === "Reaction") {
              L(60);
              C(1);
            }
          }}
          items={["Standard", "Reaction", "Interview", "Director"]}
        />
        <small>
          {layout === "Reaction"
            ? "Lower-left camera · word highlights · full payoff"
            : layout === "Interview"
              ? "Speaker above context · brief question card"
              : layout === "Director"
                ? "Use provider recommendations when available"
                : "Keep original framing and your caption preset"}
        </small>
      </div>
      <div className="line wrap">
        <small>Auto B-roll</small>
        <Toggle label="Auto B-roll" on={autoRoll} set={setAutoRoll} />
        {autoRoll && (
          <button onClick={() => api("open", { folder: "B-roll" })}>
            <FolderOpen size={15} /> Footage folder
          </button>
        )}
      </div>
      <Generation options={settings} set={setSettings} highlights={editing==="Find highlights"} reset={()=>{setSettings(defaults);setAutoRoll(false);setRenderAll(false);C(3);L(30);}}/>
      {autoRoll && (
        <small>
          Match spoken words to filenames like “city train.mp4” or reuse related
          shots from the source. Edit cutaways in Layers. Keep files in place.
        </small>
      )}
      <div className="line wrap">
        <small>
          {remote
            ? "Review before sending · " +
              (offer?.label || s.engine) +
              " · timestamped text"
            : s.profile === "Offline"
              ? "Offline · local analysis"
              : (s.engine || "Signals") + " · local editing"}
        </small>
        {remote && (!kilo || offer?.vision) && (
          <>
            <span className="grow" />
            <small>Analyze a 9-frame contact sheet</small>
            <Toggle
              label="Include sampled frames"
              on={frames}
              set={setFrames}
            />
          </>
        )}
      </div>
      {layout !== "Standard" && (
        <div className="finishCard">
          <div className="line wrap">
            <strong>Finish</strong>
            <Select
              label="Finish"
              items={["Spotlight", "Classic"]}
              value={finish}
              set={setFinish}
            />
            {finish === "Spotlight" && editing !== "Polish whole clip" && !settings.pauseCut && !settings.fillerCut && ["Auto","Custom"].includes(settings.durationMode) && (
              <>
                <span className="grow" />
                <small>Tighten pauses</small>
                <Toggle label="Tighten pauses" on={tighten} set={setTighten} />
                {editing === "Range" && tighten && (
                  <label>
                    Target (s){" "}
                    <input
                      type="number"
                      min={8}
                      max={150}
                      value={length}
                      onChange={(e) => L(+e.target.value)}
                    />
                  </label>
                )}
              </>
            )}
          </div>
          <small>
            {finish === "Spotlight"
              ? "Bigger animated captions, emphasis cuts and timed sound cues. Reaction also finds a face camera and adds blurred fill."
              : "Simple framing, original pacing and classic captions."}
          </small>
          {includeFrames && remote && (
            <small>
              One sheet samples up to three choices. Review the applied camera
              crop, visual beats and cue times in Sequence. Provider screening
              and limits apply.
            </small>
          )}
        </div>
      )}
      {editing === "Find highlights" && (
        <>
          <input
            value={prompt}
            onChange={(e) => P(e.target.value)}
            placeholder="Describe a moment, topic or idea to look for…"
          />
          <div className="line wrap">
            <Select
              value={style}
              items={[
                "Best",
                "Fresh",
                "Funny",
                "Emotional",
                "Educational",
                "Gaming",
                "Story-driven",
                "High-energy",
              ]}
              set={S}
            />
            <label>
              Clips{" "}
              <input
                type="number"
                min={1}
                max={30}
                value={count}
                onChange={(e) => C(+e.target.value)}
              />
            </label>
            <Duration o={settings} set={setSettings} />
            {settings.durationMode==="Custom" && <label>
              Seconds{" "}
              <input
                type="number"
                min={8}
                max={150}
                value={length}
                onChange={(e) => L(+e.target.value)}
              />
            </label>}
            <span className="grow" />
            <small>Fresh only</small>
            <Toggle label="Fresh only" on={fresh} set={F} />
          </div>
          <div className="line wrap">
            <button title="Choose a clip count and spread short highlights across the recording. Click Auto Edit to start." onClick={()=>{C(Math.max(1,Math.min(30,Math.floor(p.duration/24))));setSettings({...settings,durationMode:"Short",spread:true});}}>Quick batch</button>
            <small>Spread across video</small>
            <Toggle label="Spread across video" on={!!settings.spread} set={spread=>setSettings({...settings,spread})}/>
            <small>Export batch</small>
            <Toggle label="Export batch" on={renderAll} set={setRenderAll}/>
            <small>Up to 30 distinct moments. Lengths are before cleanup.</small>
          </div>
        </>
      )}
      {editing === "Range" && (
        <div className="line">
          <label>
            Start (s){" "}
            <input
              type="number"
              min={0}
              step=".1"
              value={start}
              onChange={(e) => A(+e.target.value)}
            />
          </label>
          <label>
            End (s){" "}
            <input
              type="number"
              step=".1"
              max={p.duration}
              value={end}
              onChange={(e) => B(+e.target.value)}
            />
          </label>
        </div>
      )}
      {p.notice && <small>{p.notice}</small>}
    </section>
  );
}
export default function Studio() {
  const [data, D] = useState<Obj>(),
    [page, G] = useState("Home"),
    [order, setOrder] = useState("Best first"),
    [project, I] = useState(""),
    [id, H] = useState(""),
    [note, N] = useState(""),
    [url, U] = useState(""),
    [info, M] = useState<Obj>(),
    [pending, W] = useState(false),
    [queueOpen, J] = useState(false),
    [drag, B] = useState(false),
    [player, Y] = useState<Obj>(),
    [q, Q] = useState(""),
    [copy, K] = useState(false),
    [fav, F] = useState(false),
    [more, R] = useState(false),
    [quality, Z] = useState(""),
    [date, now] = useState<Date>();
  const latest = useRef<Obj>({}),
    jobs = useRef<string[]>([]),
    projectRef = useRef(""),
    copyRef = useRef(false),
    timer = useRef<any>(null);
  async function refresh() {
    try {
      const x = await api("state");
      D(x);
      latest.current = x;
      const recent = x.jobs.filter(
        (j: any) =>
          jobs.current.includes(j.id) &&
          ["done", "paused", "error", "cancelled"].includes(j.state),
      );
      for (const j of recent) {
        jobs.current = jobs.current.filter((k) => k !== j.id);
        if (j.state !== "done") {
          toast(j.message);
          continue;
        }
        if (["Import", "Download"].includes(j.kind)) {
          if (!projectRef.current) select(j.project);
          toast("Ready for Auto Edit · " + j.title);
        } else {
          toast(j.kind + " complete · " + j.seconds + " s");
          if (j.kind === "Auto Edit" && j.project === (projectRef.current || x.projects[0]?.id)) {
            J(false);
            if (j.momentCount > 1) {
              setOrder("Latest batch");
              if (localStorage.getItem("page")==="Moments") requestAnimationFrame(()=>document.querySelector(".momentGrid")?.scrollIntoView({behavior:"smooth",block:"start"}));
            }
            if (
              j.studio && j.momentCount !== undefined && j.momentCount <= 1 &&
              ["Moments", "Editor"].includes(localStorage.getItem("page") || "")
            )
              openClip({ id: j.project }, { id: j.clip });
          }
        }
      }
    } catch (e) {
      N("Waiting for the local library…");
    }
  }
  function select(k: string) {
    I(k);
    projectRef.current = k;
    H("");
    R(false);
    if (k) localStorage.setItem("project", k);
  }
  function go(v: string) {
    G(v);
    Q("");
    J(false);
    window.scrollTo({ top: 0 });
    localStorage.setItem("page", v);
  }
  async function newSequence(project: Obj) {
    try {
      const clip = await api("new-sequence", { project: project.id });
      await refresh();
      openClip(project, clip);
    } catch (e: any) {
      toast(e.message);
    }
  }
  function openClip(p: any, c: any) {
    select(p.id);
    H(c.id);
    go("Editor");
  }
  function watch(x: any, draft = false) {
    if (x) Y({ ...x, draft });
  }
  async function queue(kind: string, options: Obj = {}) {
    const x = await api("queue", { kind, ...options });
    jobs.current.push(x.id);
    refresh();
    if (kind !== "Import") J(true);
  }
  function onFiles(op: string, paths: string[]) {
    if (!paths.length) return;
    if (op === "files") {
      select("");
      go("Moments");
      paths.forEach((path) => queue("Import", { path, copy: copyRef.current }));
      if (paths.length > 1) J(true);
    } else if (op === "relink")
      queue("Relink", { path: paths[0], project: projectRef.current });
    else
      window.dispatchEvent(
        new CustomEvent("picked", { detail: { op, paths } }),
      );
  }
  useEffect(() => {
    if (location.hash) {
      sessionStorage.setItem("studio", location.hash.slice(1));
      history.replaceState(null, "", "/");
    }
    now(new Date());
    select(localStorage.getItem("project") || "");
    const page = localStorage.getItem("page");
    if (page && pages.includes(page)) G(page);
    function message(e: any) {
      let x = e.data;
      if (x.paths) onFiles(x.op, x.paths);
    }
    native()?.addEventListener("message", message);
    function key(e: KeyboardEvent) {
      if (e.altKey && Number(e.key) >= 1 && Number(e.key) <= 8) {
        e.preventDefault();
        go(pages[+e.key - 1]);
      }
      if (e.ctrlKey && e.key === "o") {
        e.preventDefault();
        choose("files");
      }
      if (e.key === "Escape") {
        J(false);
        Y(undefined);
      }
    }
    function note(e: any) {
      clearTimeout(timer.current);
      N(e.detail);
      timer.current = setTimeout(() => N(""), 4700);
    }
    window.addEventListener("note", note);
    window.addEventListener("keydown", key);
    let active = true,
      t: any;
    async function tick() {
      await refresh();
      if (active) t = setTimeout(tick, jobs.current.length ? 1150 : 4700);
    }
    tick();
    return () => {
      active = false;
      clearTimeout(t);
      window.removeEventListener("keydown", key);
      window.removeEventListener("note", note);
      native()?.removeEventListener("message", message);
    };
  }, []);
  const [local, S] = useState<Obj>({});
  async function save(patch: Obj) {
    S((s) => ({ ...s, ...patch }));
    const r = await api("prefs", patch);
    D((x) => ({ ...x, prefs: r }));
    return r;
  }
  if (!data || !date)
    return (
      <div className="splash">
        <img width={52} src="/mark.svg" alt="" />
        Fuzzle<small>{note || "Opening your local studio…"}</small>
      </div>
    );
  let s = { ...data.prefs, ...local },
    pc = data.pc,
    all = data.projects,
    p = all.find((x: any) => x.id === project) || all[0],
    current = p?.clips.find((c: any) => c.id === id) || p?.clips[0];
  let active = data.jobs.filter((j: any) =>
      ["working", "queued", "paused", "error"].includes(j.state),
    ),
    selected = data.drives.find((v: any) => data.primary.startsWith(v.drive)),
    material = s.reduce ? "Matte" : s.material || "Matte";
  function viewJob(j: any) {
    J(false);
    if (j.project) select(j.project);
    if (j.kind === "Export") {
      go("Exports");
      watch(data?.exports.find((x: any) => x.id === j.result));
    } else if (j.kind === "Benchmark") go("Models");
    else if (j.kind === "Preview")
      watch(
        data?.previews.find((x: any) => x.id === j.result),
        true,
      );
    else go("Moments");
  }
  async function inspect() {
    W(true);
    M(undefined);
    try {
      M(await api("url", { url }));
    } finally {
      W(false);
    }
  }
  const title = (label: string, desc: string, actions?: any) => (
    <div className="heading">
      <div>
        <h1>{label}</h1>
        <small>{desc}</small>
      </div>
      {actions}
    </div>
  );
  const search = (
    <label className="search">
      <Search />
      <input
        placeholder="Search…"
        value={q}
        onChange={(e) => Q(e.target.value)}
      />
    </label>
  );
  const pick = (
    <button className="primary" onClick={() => choose("files")}>
      <FolderOpen />
      Choose video from PC
    </button>
  );
  const form = (
    <div className="importer">
      <div className="inputlink">
        <Link2 />
        <input
          value={url}
          type="url"
          onChange={(e) => {
            U(e.target.value);
            M(undefined);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && url) inspect();
          }}
          placeholder="Paste a video link"
          aria-label="Video link"
        />
        <button
          disabled={!url || pending}
          title="Inspect link"
          onClick={inspect}
        >
          {pending ? "…" : <ArrowRight />}
        </button>
      </div>
      {pick}
    </div>
  );
  const meta = info && (
    <section>
      <Row
        name={info.title || info.site}
        info={[
          info.site,
          info.duration ? time(info.duration) : "",
          info.size ? size(info.size) : "Size unknown",
        ]
          .filter(Boolean)
          .join(" · ")}
      >
        <Select
          value={quality || s.quality || "1080"}
          items={["720", "1080", "1440", "2160"]}
          set={Z}
        />
        <button
          className="primary"
          onClick={() => {
            select("");
            queue("Download", {
              url,
              meta: info,
              quality: quality || s.quality || "1080",
            });
            M(undefined);
            U("");
          }}
        >
          Download
        </button>
      </Row>
    </section>
  );
  const copyChoice = (
    <label
      className="check"
      title="Keep a managed copy for removable media. Requires the full source size."
    >
      <input
        type="checkbox"
        checked={copy}
        onChange={(e) => {
          copyRef.current = e.target.checked;
          K(e.target.checked);
        }}
      />
      Copy to library{copy ? " · uses full file size" : ""}
    </label>
  );
  function card(x: any) {
    return (
      <article key={x.id} className="project">
        <button
          className="poster"
          onClick={() => {
            select(x.id);
            go("Moments");
          }}
        >
          <img alt={x.title} src={media("cover", x.id)} />
          <span>{time(x.duration)}</span>
        </button>
        <div className="between">
          <button
            className="text truncate"
            onClick={() => {
              select(x.id);
              go("Moments");
            }}
          >
            {x.title}
          </button>
          <button
            className="icon"
            title="Favorite"
            onClick={() =>
              api("mark", { id: x.id, favorite: !x.favorite }).then(refresh)
            }
          >
            <Heart fill={x.favorite ? "currentColor" : "none"} />
          </button>
        </div>
        <small>
          {x.collection ? x.collection + " · " : ""}
          {x.width} × {x.height} ·{" "}
          {x.clips.length ? x.clips.length + " moments" : "Ready to edit"}
        </small>
      </article>
    );
  }
  const props = {
    s,
    data: { ...data, prefs: s },
    save,
    queue,
    p,
    id: current?.id,
    openClip,
    go,
    watch,
  };
  const empty = (
    <Empty
      icon={FileVideo}
      title="Start with a video"
      desc="Choose a recording to create moments here."
    >
      {pick}
    </Empty>
  );
  const color = s.accent
    ? parseInt(s.accent.slice(1, 3), 16) * 0.3 +
        parseInt(s.accent.slice(3, 5), 16) * 0.59 +
        parseInt(s.accent.slice(5), 16) * 0.11 >
      148
      ? "#111"
      : "white"
    : undefined;
  return (
    <MotionConfig reducedMotion={s.motion === false ? "always" : "user"}>
      <div
        className="studio"
        data-theme={s.theme || "Tatami"}
        data-material={material}
        data-compact={s.density === "Compact"}
        data-motion={s.motion !== false}
        style={
          {
            "--radius": (s.radius ?? 13) + "px",
            "--accent": s.accent || undefined,
            "--inverse": color,
            "--alpha": (s.opacity ?? 78) + "%",
            "--grain": (s.texture ?? 25) / 100,
            "--blur": (s.blur ?? 14) + "px",
            "--shadow": (s.shadow ?? 16) / 300,
            "--shine": (s.light ?? 35) / 100,
            fontFamily: s.font || undefined,
            fontSize: (s.zoom || 14) + "px",
          } as React.CSSProperties
        }
        onPointerMove={(e) => {
          if (material === "Liquid Glass")
            e.currentTarget.style.setProperty(
              "--mx",
              (e.clientX / innerWidth) * 100 + "%",
            );
        }}
        onDragOver={(e) => {
          e.preventDefault();
          if (!(e.target as HTMLElement).closest("[data-drop]")) B(true);
          else B(false);
        }}
        onDragLeave={(e) => {
          if (!e.relatedTarget) B(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          B(false);
          if (e.dataTransfer.files.length && native())
            native().postMessageWithAdditionalObjects(
              (e.target as HTMLElement)
                .closest("[data-drop]")
                ?.getAttribute("data-drop") || "drop",
              Array.from(e.dataTransfer.files),
            );
          else if (e.dataTransfer.getData("text")) {
            U(e.dataTransfer.getData("text"));
            go("Home");
          }
        }}
      >
        <header>
          <button className="brand" onClick={() => go("Home")}>
            <img src="/mark.svg" alt="" />
            Fuzzle
          </button>
          <span className="tag">2.1</span>
          <div className="grow" />
          <span className="status">
            <i />
            Local studio
          </span>
          <button className="queuebtn" onClick={() => J(!queueOpen)}>
            <ListVideo />
            Queue{active.length > 0 && <b>{active.length}</b>}
          </button>
        </header>
        <nav>
          {pages.map((x, i) => {
            const Icon = icons[i];
            return (
              <button
                key={x}
                title={x + "  ·  Alt+" + (i + 1)}
                aria-label={x}
                aria-current={page === x ? "page" : undefined}
                onClick={() => go(x)}
              >
                <Icon />
                <span>{x}</span>
              </button>
            );
          })}
        </nav>
        <main
          className={
            ["Appearance", "Settings", "Models"].includes(page)
              ? "narrow"
              : page === "Editor"
                ? "editpage"
                : ""
          }
        >
          <motion.div
            key={page}
            initial={{ opacity: 0.4, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18 }}
          >
            {page === "Home" && (
              <>
                <section className="hero">
                  <Landscape />
                  <div className="rel">
                    <div className="eyebrow">
                      {date.toLocaleDateString("en-US", {
                        weekday: "long",
                        month: "long",
                        day: "numeric",
                      })}
                    </div>
                    <h1>
                      Good{" "}
                      {date.getHours() < 12
                        ? "morning"
                        : date.getHours() < 18
                          ? "afternoon"
                          : "evening"}
                      {s.name ? ", " + s.name : ""}.
                    </h1>
                    <p>Paste a link or drop a video to start editing.</p>
                    {form}
                    <div className="line hint wrap">
                      <span>MP4, MOV, MKV, WebM, AVI</span>
                      <i>·</i>
                      {copyChoice}
                    </div>
                  </div>
                </section>
                {meta}
                <div className="stats">
                  {[
                    ["Projects", all.length, LibraryBig, "Library"],
                    [
                      "Moments",
                      all.reduce((n: number, x: any) => n + x.clips.length, 0),
                      Clapperboard,
                      "Moments",
                    ],
                    ["Exports", data.exports.length, FolderOutput, "Exports"],
                    [
                      "In progress",
                      active.filter((j: any) =>
                        ["working", "queued"].includes(j.state),
                      ).length,
                      Activity,
                      "Queue",
                    ],
                  ].map(([n, v, Icon, target]: any, i) => (
                    <button
                      key={n}
                      onClick={() => (i === 3 ? J(true) : go(target))}
                    >
                      <span>
                        <i className={"tone" + i}>
                          <Icon />
                        </i>
                        {n}
                      </span>
                      <b>{v}</b>
                    </button>
                  ))}
                </div>
                {active.length > 0 && (
                  <section>
                    <div className="between">
                      <h3>Activity</h3>
                      <button className="text" onClick={() => J(true)}>
                        View queue
                        <ChevronRight />
                      </button>
                    </div>
                    <Jobs jobs={active.slice(0, 2)} open={viewJob} />
                  </section>
                )}
                <div className="between top">
                  <h2>Continue editing</h2>
                  <button className="text" onClick={() => go("Library")}>
                    All projects
                    <ChevronRight />
                  </button>
                </div>
                {all.length ? (
                  <div className="cards">{all.slice(0, 3).map(card)}</div>
                ) : (
                  <section className="start">
                    <i>
                      <Film size={23} />
                    </i>
                    <div className="grow">
                      <h3>Your library is empty</h3>
                      <small>
                        Imported videos, saved edits and exports will appear
                        here.
                      </small>
                    </div>
                    <button onClick={() => choose("files")}>
                      <Plus />
                      Import video
                    </button>
                  </section>
                )}
                <div className="duo">
                  <section>
                    <div className="between">
                      <h3>Workstation</h3>
                      <button className="text" onClick={() => go("Models")}>
                        {s.profile || "Hybrid Auto"}
                        <ChevronRight />
                      </button>
                    </div>
                    <div className="readings">
                      {[
                        ["CPU", pc.cpu, "%"],
                        ["GPU", pc.load, "%"],
                        ["Memory", pc.available, " GB free"],
                        ["GPU temp", pc.temp, "°C"],
                      ].map(([name, v, u]) => (
                        <div key={name}>
                          <small>{name}</small>
                          <b>{v != null ? v + u : "—"}</b>
                        </div>
                      ))}
                    </div>
                  </section>
                  <section>
                    <div className="between">
                      <h3>Storage</h3>
                      <button className="text" onClick={() => go("Settings")}>
                        Manage
                        <ChevronRight />
                      </button>
                    </div>
                    {selected && (
                      <>
                        <progress
                          max={selected.total}
                          value={selected.total - selected.free}
                        />
                        <div className="between">
                          <small>
                            {selected.drive} · {selected.type || "Primary"}
                          </small>
                          <small>
                            {size(selected.free)} free of {size(selected.total)}
                          </small>
                        </div>
                      </>
                    )}
                  </section>
                </div>
              </>
            )}
            {page === "Library" && (
              <>
                {title(
                  "Library",
                  "Linked recordings and managed downloads.",
                  <div className="line">
                    {search}
                    <button title="Favorites" onClick={() => F(!fav)}>
                      <Heart fill={fav ? "currentColor" : "none"} />
                    </button>
                  </div>,
                )}
                {form}
                {copyChoice}
                {meta}
                <div className="cards">
                  {all
                    .filter(
                      (x: any) =>
                        (!fav || x.favorite) &&
                        [
                          x.title,
                          x.collection,
                          x.creator,
                          ...x.clips.map((c: any) => c.quote),
                        ]
                          .join(" ")
                          .toLowerCase()
                          .includes(q.toLowerCase()),
                    )
                    .map(card)}
                </div>
                {!all.length && empty}
              </>
            )}
            {page === "Moments" && (
              <>
                {title(
                  "Moments",
                  "Choose a recording, then let Auto Edit prepare a first cut.",
                  p && (
                    <select
                      aria-label="Recording"
                      value={p.id}
                      onChange={(e) => select(e.target.value)}
                    >
                      {all.map((x: any) => (
                        <option key={x.id} value={x.id}>
                          {x.title}
                        </option>
                      ))}
                    </select>
                  ),
                )}
                {p ? (
                  <>
                    <button className="wide" onClick={() => newSequence(p)}>
                      <ScissorsLineDashed />
                      Edit full video
                    </button>
                    <Discover
                      key={p.id + String(more)}
                      p={p}
                      queue={queue}
                      s={s}
                      remoteState={data.remote[0]}
                      initial={more ? "Find highlights" : null}
                    />
                    <details>
                      <summary>Source & collection</summary>
                      <section>
                        <small>{p.path}</small>
                        <div className="line wrap">
                          <button
                            onClick={() => api("open", { project: p.id })}
                          >
                            <FolderOpen />
                            Locate source
                          </button>
                          <button
                            onClick={() => {
                              projectRef.current = p.id;
                              choose("relink");
                            }}
                          >
                            Relink
                          </button>
                          <input
                            key={p.id}
                            defaultValue={p.collection}
                            placeholder="Collection name"
                            onBlur={(e) =>
                              api("mark", {
                                id: p.id,
                                collection: e.target.value,
                              }).then(refresh)
                            }
                          />
                        </div>
                      </section>
                    </details>
                    <div className="between top wrap">
                      <h2>{order==="Latest batch"?p.clips.filter((c:Obj)=>c.batch===p.batch).length:p.clips.length} moments</h2>
                      <Select label="Sort moments" value={order} items={["Best first","Timeline","Latest batch"]} set={setOrder}/>
                      {p.clips.length>0 && <button onClick={async()=>{
                        const all=p.clips.filter((c:Obj)=>c.batch===p.batch);
                        if(!window.confirm("Queue "+all.length+" exports from the latest batch?"))return;
                        for(const c of all) await queue("Export",{project:p.id,clip:await api("clip",{project:p.id,id:c.id})});
                      }}>Export latest batch</button>}
                      {search}
                      <button
                        onClick={() => {
                          R(true);
                          window.scrollTo({ top: 0 });
                        }}
                      >
                        <Plus />
                        Find more
                      </button>
                    </div>
                    <div className="momentGrid">
                    {p.clips.filter((c:Obj)=>order!=="Latest batch" || c.batch===p.batch).sort((a:Obj,b:Obj)=>order==="Timeline"?a.start-b.start:(b.score||0)-(a.score||0))
                      .filter((c: any) =>
                        (c.hook + " " + c.quote)
                          .toLowerCase()
                          .includes(q.toLowerCase()),
                      )
                      .map((c: any) => {
                        const preview = data.previews.find(
                          (x: any) => x.clip === c.id,
                        );
                        return (
                          <section className="moment" key={c.id}>
                            {(() => {
                              const e=data.exports.find((x:Obj)=>x.clip===c.id);
                              return (e || preview) ? <video className="reel" controls preload="metadata" src={media(e?"export":"preview",(e||preview).id)+"#t=0.15"}/> :
                                <button className="reelStill" title="Render preview" onClick={async()=>queue("Preview",{project:p.id,clip:await api("clip",{project:p.id,id:c.id})})}>
                                  <img loading="lazy" alt="" onError={e=>{if(e.currentTarget.src.includes("/poster/"))e.currentTarget.src=media("cover",p.id)}} src={media(c.poster?"poster":"cover",c.poster || p.id)}/><span>{c.hook}</span><Play/><b>{time(c.end-c.start)}</b>
                                </button>;
                            })()}
                            <div className="line">

                              <div className="grow">
                                <h3>{c.hook}</h3>
                                <small>
                                  Batch {c.batch} · {time(c.start)} –{" "}
                                  {time(c.end)} · {c.timeline?.captionsOn===false?"Off":c.timeline?.captionLook || c.preset}
                                </small>
                              </div>
                              {c.score != null && (
                                <span
                                  className="score"
                                  title="Editorial estimate out of 100. This is not a prediction of views."
                                >
                                  {c.score}/100
                                </span>
                              )}
                            </div>
                            {c.virality && (
                              <small title="Each category scores up to 25 points">
                                Hook {c.virality.hook} · Engagement {c.virality.engagement} · Value {c.virality.value} · Shareability {c.virality.shareability}
                              </small>
                            )}
                            {c.autoRoll && (
                              <small>{c.timeline?.overlays?.filter((o: Obj) => o.autoRoll).length || 0} B-roll shots · {c.autoRoll}</small>
                            )}
                            {c.ranking && (
                              <small>
                                {c.ranking.provider} · {c.ranking.model}{" "}
                                {c.ranking.frames
                                  ? " · " + c.ranking.frames + " stills"
                                  : ""}{" "}
                                {c.ranking.fallback || c.ranking.reason}
                              </small>
                            )}
                            {c.quote && <details><summary>Transcript</summary><p>{c.quote}</p></details>}
                            <div className="between wrap">
                              <small>{c.reason}</small>
                              <div className="line wrap">
                                {preview && (
                                  <button onClick={() => watch(preview, true)}>
                                    <Play />
                                    Preview
                                  </button>
                                )}
                                <button onClick={() => openClip(p, c)}>
                                  Edit
                                </button>
                                <button
                                  className="primary"
                                  onClick={async () =>
                                    queue("Export", {
                                      project: p.id,
                                      clip: await api("clip", {
                                        project: p.id,
                                        id: c.id,
                                      }),
                                    })
                                  }
                                >
                                  <ArrowDownToLine />
                                  Export
                                </button>
                              </div>
                            </div>
                          </section>
                        );
                      })}
                    </div>
                  </>
                ) : (
                  empty
                )}
              </>
            )}
            {page === "Editor" &&
              (current ? (
                <Editor
                  key={current.id}
                  {...props}
                  autoControls={
                    <Discover
                      p={p}
                      queue={queue}
                      s={s}
                      remoteState={data.remote[0]}
                      initial="Find highlights"
                    />
                  }
                />
              ) : p ? (
                <Empty
                  icon={ScissorsLineDashed}
                  title="Start an edit"
                  desc="Edit the recording directly or find highlights in Moments."
                >
                  <button className="primary" onClick={() => newSequence(p)}>
                    Edit full video
                  </button>
                  <button onClick={() => go("Moments")}>
                    Open moments
                    <ArrowRight />
                  </button>
                </Empty>
              ) : (
                empty
              ))}
            {page === "Exports" && (
              <>
                {title(
                  "Exports",
                  "Verified renders and their source ranges.",
                  <button onClick={() => api("open", { folder: "Exports" })}>
                    <FolderOpen />
                    Open folder
                  </button>,
                )}
                {!data.exports.length && (
                  <Empty
                    icon={FolderOutput}
                    title="No exports yet"
                    desc="Export a moment to save a finished video here."
                  />
                )}
                {data.exports.map((x: any) => (
                  <section key={x.id}>
                    <Row
                      name={x.title}
                      info={
                        time(x.duration) +
                        " · " +
                        x.width +
                        " × " +
                        x.height +
                        " · " +
                        size(x.size) +
                        " · " +
                        x.encoder
                      }
                    >
                      <button onClick={() => watch(x)}>
                        <Play />
                        Play
                      </button>
                      <button
                        title="Open folder"
                        onClick={() => api("open", { export: x.id })}
                      >
                        <FolderOpen />
                      </button>
                    </Row>
                    {x.settings?.timeline && (
                      <div className="line wrap">
                        <button
                          onClick={() => {
                            select(x.project);
                            go("Moments");
                            queue("Auto Edit", {
                              project: x.project,
                              recreate: x.id,
                              preview: false,
                            });
                          }}
                        >
                          Recreate edit
                        </button>
                        <button
                          className="primary"
                          onClick={() => {
                            select(x.project);
                            go("Moments");
                            queue("Auto Edit", {
                              project: x.project,
                              recreate: x.id,
                              dress: true,
                              preview: false,
                            });
                          }}
                        >
                          Add Spotlight FX
                        </button>
                        <small>
                          New version · preserves source cuts and dialogue ·
                          runs locally
                        </small>
                      </div>
                    )}
                    <details>
                      <summary>Source and output</summary>
                      <small>
                        {x.source} · {time(x.settings.start)} –{" "}
                        {time(x.settings.end)}
                      </small>
                      <small>{x.path}</small>
                      <button
                        onClick={() => {
                          select(x.project);
                          H(x.clip);
                          go("Editor");
                        }}
                      >
                        Open edit
                      </button>
                    </details>
                  </section>
                ))}
              </>
            )}
            {page === "Models" && <Models {...props} />}
            {page === "Appearance" && <Appearance {...props} />}
            {page === "Settings" && <Settings {...props} />}
          </motion.div>
        </main>
        {queueOpen && (
          <div className="shade" onMouseDown={() => J(false)}>
            <aside onMouseDown={(e) => e.stopPropagation()}>
              <div className="between">
                <h2>Processing queue</h2>
                <button onClick={() => J(false)} title="Close queue">
                  <X />
                </button>
              </div>
              {!data.jobs.length && <small>Nothing is waiting.</small>}
              <Jobs full jobs={data.jobs} open={viewJob} />
            </aside>
          </div>
        )}
        {player && (
          <div className="shade" onMouseDown={() => Y(undefined)}>
            <section
              className="player"
              onMouseDown={(e) => e.stopPropagation()}
            >
              <div className="between">
                <h3>{player.title}</h3>
                <button onClick={() => Y(undefined)}>
                  <X />
                </button>
              </div>
              <video
                autoPlay
                controls
                src={media(player.draft ? "preview" : "export", player.id)}
              />
              <small>{player.path}</small>
            </section>
          </div>
        )}
        {note && (
          <div role="status" className="toast">
            {note}
          </div>
        )}
        {drag && <div className="drop">Drop videos here</div>}
      </div>
    </MotionConfig>
  );
}
