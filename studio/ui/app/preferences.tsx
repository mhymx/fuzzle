import { useState, useEffect } from "react";
import {
  RefreshCw,
  FolderOpen,
  Gauge,
  CircleCheck,
  Search,
  RotateCcw,
  Laptop,
  CloudOff,
  Palette,
  HardDrive,
  ChevronRight,
  Download,
  Sun,
  Globe,
} from "lucide-react";
import {
  themes,
  materials,
  profiles,
  fonts,
  Row,
  Select,
  Toggle,
  Field,
  Swatch,
  gb,
  size,
  api,
  choose,
  toast,
  Obj,
} from "./client";

export function Appearance({ s, save }: any) {
  const theme = s.theme || "Tatami",
    material = s.material || "Matte";
  const pick = (t: string) =>
    save({
      theme: t,
      recent: Array.from(new Set([theme, ...(s.recent || [])]))
        .filter((x) => x !== t)
        .slice(0, 3),
    });
  return (
    <>
      <div className="heading">
        <div>
          <h1>Appearance</h1>
          <small>
            Personalize the studio. Your footage keeps its original colors.
          </small>
        </div>
        <button
          onClick={() =>
            save({
              theme: "Tatami",
              material: "Matte",
              font: "Segoe UI",
              zoom: 14,
              blur: 14,
              texture: 25,
              opacity: 78,
              radius: 13,
              density: "Comfortable",
              light: 35,
              shadow: 16,
              accent: "",
              motion: true,
              reduce: false,
            })
          }
        >
          <RotateCcw />
          Reset
        </button>
      </div>
      <h4>Studio themes</h4>
      <section>
        <div className="swatches">
          {themes.map((t) => (
            <Swatch key={t} theme={t} set={pick} chosen={theme === t} />
          ))}
        </div>
        <Row
          name={theme}
          info={
            [
              "Woven linen and warm oak",
              "Diffused light on frosted screens",
              "Ink on porcelain",
              "Sage and cream",
              "Soft stationery grain",
              "Charcoal with brushed gold",
              "Low light, high contrast",
              "Neutral blacks and whites from OpenCut",
            ][themes.indexOf(theme)]
          }
        >
          {s.recent?.length > 0 && <small>Recent</small>}
          {s.recent?.map((t: string) => (
            <button key={t} onClick={() => pick(t)}>
              {t}
            </button>
          ))}
        </Row>
      </section>
      <h4>Surfaces</h4>
      <section>
        <Row name="Material" info="Applies to panels and floating controls.">
          <div className="segment">
            {materials.map((t) => (
              <button
                className={material === t ? "active" : ""}
                onClick={() => save({ material: t })}
                key={t}
              >
                {t}
              </button>
            ))}
          </div>
        </Row>
        <Row name="Reduce transparency">
          <Toggle
            label="Reduce transparency"
            on={s.reduce}
            set={(v) => save({ reduce: v })}
          />
        </Row>
        <Row name="Motion" info="Respects your Windows motion preferences.">
          <Toggle
            label="Motion"
            on={s.motion !== false}
            set={(v) => save({ motion: v })}
          />
        </Row>
        {material !== "Matte" && !s.reduce && (
          <>
            <Field
              name="Opacity"
              min={55}
              max={95}
              value={s.opacity ?? 78}
              set={(v: number) => save({ opacity: v })}
            />
            <Field
              name="Background blur"
              max={26}
              value={s.blur ?? 14}
              set={(v: number) => save({ blur: v })}
            />
            <Field
              name="Edge reflections"
              value={s.light ?? 35}
              set={(v: number) => save({ light: v })}
            />
          </>
        )}
      </section>
      <h4>Typography & details</h4>
      <section>
        <Row name="Interface type">
          <Select
            items={fonts}
            value={s.font || "Segoe UI"}
            set={(font) => save({ font })}
          />
        </Row>
        <Field
          name="Text size"
          value={s.zoom || 14}
          min={12}
          max={18}
          set={(zoom: number) => save({ zoom })}
        />
        <Row name="Density">
          <Select
            items={["Comfortable", "Compact"]}
            value={s.density || "Comfortable"}
            set={(density) => save({ density })}
          />
        </Row>
        <Row name="Accent">
          <input
            type="color"
            aria-label="Accent"
            value={s.accent || "#345447"}
            onChange={(e) => save({ accent: e.target.value })}
          />
          <button onClick={() => save({ accent: "" })}>Use theme</button>
        </Row>
        {[
          ["Corner radius", "radius", 13, 22],
          ["Texture", "texture", 25, 85],
          ["Shadow", "shadow", 16, 60],
        ].map(([name, k, n, max]) => (
          <Field
            key={k}
            name={name}
            max={max}
            value={s[k] ?? n}
            set={(v: number) => save({ [k]: v })}
          />
        ))}
      </section>
    </>
  );
}
export { Providers as Models } from "./providers";
export function Storage({ data, save, queue }: any) {
  const s = data.prefs,
    [info, set] = useState<Obj>({}),
    [path, primary] = useState(""),
    [a, edit] = useState<Obj>(s);
  function scan(clear = false) {
    api("storage", { clear }).then(set);
  }
  useEffect(() => {
    scan();
    function folder(e: any) {
      if (e.detail.op === "primary") primary(e.detail.paths[0]);
      if (e.detail.op === "assistant") change(e.detail.paths[0]);
    }
    window.addEventListener("picked", folder);
    return () => window.removeEventListener("picked", folder);
  }, [data.drives.length]);
  function change(path: string) {
    let d = data.drives.find((x: any) =>
      path.toUpperCase().startsWith(x.drive),
    );
    if (!d) return;
    edit((x: any) => ({
      ...x,
      assistant: path,
      cap: Math.floor((d.cap / gb) * 100) / 100,
      reserve: Math.ceil((d.reserve / gb) * 10) / 10,
    }));
  }
  let disk = data.drives.find((x: any) => a.assistant?.startsWith(x.drive)),
    main = data.drives.find((x: any) => data.primary.startsWith(x.drive));
  return (
    <>
      <h4>Storage & cache</h4>
      <section>
        <Row name="Primary library" info={data.primary}>
          <button onClick={() => api("open", {})}>
            <FolderOpen />
            Open
          </button>
          <button onClick={() => choose("primary")}>Relocate</button>
        </Row>
        {path && (
          <Row
            name="Copy and verify"
            info={path + " · Original files stay in place."}
          >
            <button
              onClick={() => {
                queue("Relocate", { path });
                primary("");
              }}
            >
              Start move
            </button>
          </Row>
        )}
        {data.drives.map((d: any) => (
          <div key={d.drive} className="drive">
            <div className="between">
              <b>
                {d.drive} {d.label} · Disk {d.disk} · {d.type || "Unknown"}
              </b>
              <small>
                {size(d.free)} free of {size(d.total)}
              </small>
            </div>
            <progress value={d.total - d.free} max={d.total} />
          </div>
        ))}
        <div className="line wrap">
          {Object.entries(info.usage || {}).map(([k, v]: any) => (
            <button key={k} onClick={() => api("open", { folder: k })}>
              {k} · {size(v)}
            </button>
          ))}
        </div>
        <Row
          name="Assistant drive"
          info="Temporary analysis only. Auto waits for contention or limited primary space."
        >
          <Select
            value={a.mode || "Off"}
            items={["Off", "Auto", "Custom"]}
            set={(mode) => edit({ ...a, mode })}
          />
        </Row>
        {a.mode && a.mode !== "Off" && (
          <>
            <Row
              name={a.assistant || "Pick a scratch folder"}
              info={
                disk?.disk === main?.disk
                  ? "Shares the primary disk."
                  : disk
                    ? "Projected remaining · " + size(disk.free - a.cap * gb)
                    : "Choose a separate SSD if available."
              }
            >
              <button onClick={() => choose("assistant")}>
                <FolderOpen />
                Choose
              </button>
            </Row>
            {disk && (
              <Row
                name="Budget in GB"
                info="Jobs fall back to primary when they cannot fit."
              >
                <label>
                  Cap{" "}
                  <input
                    type="number"
                    min=".01"
                    step=".1"
                    value={a.cap}
                    onChange={(e) => edit({ ...a, cap: +e.target.value })}
                  />
                </label>
                <label>
                  Reserve{" "}
                  <input
                    type="number"
                    min="0"
                    step=".1"
                    value={a.reserve}
                    onChange={(e) => edit({ ...a, reserve: +e.target.value })}
                  />
                </label>
              </Row>
            )}
          </>
        )}
        <Row
          name={"Scratch · " + size(info.scratch)}
          info={"Reclaimable · " + size(info.reclaim)}
        >
          <button onClick={() => scan(true)}>Clear cache</button>
          <button
            className="primary"
            disabled={a.mode && a.mode !== "Off" && !disk}
            onClick={() =>
              save({
                assistant: a.assistant || "",
                mode: a.mode || "Off",
                cap: a.cap,
                reserve: a.reserve,
              }).then(() => {
                scan();
                toast("Storage preferences saved");
              })
            }
          >
            Apply storage
          </button>
        </Row>
      </section>
    </>
  );
}
export function Settings(props: any) {
  const { data, save, go } = props,
    s = data.prefs;
  const [q, search] = useState("");
  const show = (name: string) => name.toLowerCase().includes(q.toLowerCase());
  return (
    <>
      <div className="heading">
        <div>
          <h1>Settings</h1>
          <small>Saved on this computer.</small>
        </div>
        <label className="search">
          <Search />
          <input
            placeholder="Search settings"
            value={q}
            onChange={(e) => search(e.target.value)}
          />
        </label>
      </div>
      {show(
        "General appearance theme models local qwen kilo nemotron routing providers profile processing audio voice captions downloads",
      ) && (
        <>
          <h4>General</h4>
          <section>
            <Row name="Display name">
              <input
                value={s.name || ""}
                placeholder="Your name"
                onChange={(e) => save({ name: e.target.value })}
              />
            </Row>
            {data.station && (
              <Row
                name="Previous workstation"
                info="Use your original account and projects while SupoClip is running."
              >
                <button onClick={() => api("legacy", {})}>Open SupoClip</button>
              </Row>
            )}
            <Row
              name="Appearance"
              info={(s.theme || "Tatami") + " · " + (s.material || "Matte")}
            >
              <button onClick={() => go("Appearance")}>
                <Palette />
                Customize
                <ChevronRight />
              </button>
            </Row>
            <Row name="Processing">
              <Select
                items={profiles}
                value={s.profile || profiles[0]}
                set={(profile) => save({ profile })}
              />
              <button onClick={() => go("Models")}>
                AI providers
                <ChevronRight />
              </button>
            </Row>
            <Row
              name="Speech language"
              info="Use auto for mixed-language conversations."
            >
              <Select
                items={["auto", "en", "fil", "taglish", "ja", "es"]}
                value={s.language || "auto"}
                set={(language) => save({ language })}
              />
            </Row>
            <Row name="Captions" info="Default style for new moments.">
              <Select
                items={["Studio Mint", "Studio Ember", "Paper", "Off"]}
                value={s.preset || "Studio Mint"}
                set={(preset) => save({ preset })}
              />
            </Row>
            <Row name="Downloads" info="Maximum preferred resolution">
              <Select
                items={["720", "1080", "1440", "2160"]}
                value={s.quality || "1080"}
                set={(quality) => save({ quality })}
              />
            </Row>
            <Row
              name="Audio & voice"
              info="Windows speech is available in Editor. Gemini sends script text and may incur charges."
            >
              <Toggle
                label="Enable Gemini"
                on={s.cloud}
                set={(cloud) => save({ cloud })}
              />
            </Row>
          </section>
        </>
      )}
      {show("storage cache drive disk folder library") && (
        <Storage {...props} />
      )}
      {show(
        "Performance privacy keyboard shortcuts updates licenses about",
      ) && (
        <>
          <h4>System</h4>
          <section>
            <Row
              name="Performance"
              info="Automatic tries NVIDIA encoding before CPU."
            >
              <Select
                value={s.encoder || "Automatic"}
                items={["Automatic", "CPU"]}
                set={(encoder) => save({ encoder })}
              />
              <button
                onClick={() =>
                  api("rescan", {}).then(() => toast("Hardware scan started"))
                }
              >
                Rescan
              </button>
            </Row>
            <Row
              name="Privacy"
              info="Local library · no telemetry or automatic publishing. URL imports contact the source."
            />
            <Row
              name="Keyboard shortcuts"
              info="Alt + 1–8 to switch views · Ctrl + O to import · Ctrl + Z to undo in Editor"
            />
            <Row
              name="Updates & repair"
              info="Rerun FuzzleClips Setup with the same destination to replace the app and keep your library."
            />
            <Row
              name="About & licenses"
              info="Fuzzle 2.1 · Windows video editor"
            >
              <button onClick={() => choose("notices")}>Notices</button>
            </Row>
            <div className="line wrap credit">
              Based on SupoClip.{" "}
              <a
                href="https://github.com/FujiwaraChoki/supoclip"
                target="_blank"
              >
                Original repository
              </a>{" "}
              ·{" "}
              <a href="https://www.supoclip.com/" target="_blank">
                Official website
              </a>
            </div>
          </section>
        </>
      )}
    </>
  );
}
