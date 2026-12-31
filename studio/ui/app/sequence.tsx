import { Graphics } from "./graphics";
import { Library } from "./library";
import { dBToLinear } from "./opencut/timeline/audio-state";
import { getBarFractionFromOutputAmplitude } from "./opencut/timeline/audio-display";
import { Framing } from "./framing";
import { useState } from "react";
import { Row, Toggle, Select, Field, Obj, time, toast, choose } from "./client";
import {
  Scissors,
  Plus,
  MapPin,
  Trash2,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { getTimelineDurationForSourceSpan } from "./opencut/retime/resolve";
import { splitRetimeAtClipTime } from "./opencut/retime/split";
import { clampRetimeRate } from "./opencut/retime/rate";
import { resolveTimelineSnap } from "./opencut/timeline/snapping/resolve";
import { getBezierPoint } from "./opencut/animation/bezier";
import { timelineTimeToSnappedPixels } from "./opencut/timeline/pixel-utils";
import { rippleShiftElements } from "./opencut/ripple/shift";
const fmt = (v: number) => Math.round(v * 1000) / 1000;
function duration(r: Obj, t: Obj, rate: number) {
  const length = r.end - r.start,
    n =
      Math.abs(r.rate - r.endRate) > 0.001
        ? Math.min(6, Math.max(1, Math.floor(length * 2)))
        : 1;
  let total = Math.round((r.hold || 0) * rate);
  for (let i = 0; i < n; i++) {
    const u = (i + 0.5) / n,
      f =
        t.ease === "Smooth"
          ? getBezierPoint({ progress: u, p0: 0, p1: 0, p2: 1, p3: 1 })
          : u;
    const speed = clampRetimeRate({ rate: r.rate + (r.endRate - r.rate) * f });
    total += Math.max(
      1,
      Math.round(
        rate *
          getTimelineDurationForSourceSpan({
            sourceSpan: length / n,
            retime: { rate: speed },
          }),
      ),
    );
  }
  return total / rate;
}
export function Sequence({
  c,
  edit,
  at,
  seek,
  p,
  analysis,
  words,
  data,
  selected,
  setSel,
  page,
  view,
  art,
  selectGraphic,
}: any) {
  const [snap, toggle] = useState(true);
  const t: Obj = {
      fx: [],
      graphics: [],
      canvasMode: "Studio",
      captionsOn: true,
      brightness: 0,
      contrast: 1,
      saturation: 1,
      temperature: 0,
      sharpness: 0,
      rotation: "0",
      stabilize: false,
      cleanVoice: false,
      outputSize: "1080p",
      chromatic: 0,
      motionBlur: false,
      overlayStyle: "None",
      tagMotion: "Bounce",
      cameraOn: true,
      cameraX: 3.2,
      cameraY: 65.3,
      blur: 15,
      headlineSize: 100,
      headlineY: c.timeline.layout === "Reaction" ? 23.7 : 33,
      captionFont: "Impact",
      headlineStyle: "Paper",
      soundMix: "Soft",
      accent: "Cyan",
      outline: 6,
      punchZoom: 1.07,
      ...c.timeline,
    },
    rows = t.cuts,
    i = Math.min(selected, rows.length - 1),
    r = rows[i],
    rate = /^(24|25|30|50|60) fps$/.test(t.outputRate || "")
      ? parseInt(t.outputRate)
      : Number(p.rate.split("/")[0]) / Number(p.rate.split("/")[1]) || 30;
  const update = (diff: Obj) => edit({ timeline: { ...t,
    ...(diff.accent ? {captionActive:undefined,captionBase:undefined,captionLook:undefined} : {}),
    ...(diff.layout || diff.composition || diff.canvasMode || diff.cameraOn ? {fullFrame:false} : {}),
    ...diff } });
  const reorder = (target: number) => {
    const list = [...rows];
    const v = list.splice(i, 1)[0];
    list.splice(target, 0, v);
    update({ cuts: list });
    setSel(target);
  };
  const cuts = (values: Obj[]) => update({ cuts: values });
  const patch = (diff: Obj) =>
    cuts(rows.map((o: Obj, k: number) => (k === i ? { ...o, ...diff } : o)));
  const pct = (n: number) =>
    Math.min(100, Math.max(0, ((n - c.start) * 100) / (c.end - c.start))) + "%";
  const points = [
    ...t.markers,
    ...words.map((w: Obj) => w.start),
    ...rows.map((x: Obj) => x.start),
  ].map((time) => ({ time, type: "bookmark" as const }));
  const place = (v: number) =>
    fmt(
      Math.round(
        (snap
          ? resolveTimelineSnap({
              targetTime: v,
              maxSnapDistance: 0.105,
              snapPoints: points,
            }).snappedTime
          : v) * rate,
      ) / rate,
    );
  const total = rows.reduce(
    (sum: number, v: Obj) => sum + duration(v, t, rate),
    0,
  );
  const split = () => {
    const n = place(at),
      k = rows.findIndex(
        (row: Obj) => n > row.start + 1 / rate && n < row.end - 1 / rate,
      );
    if (k < 0) return toast("Move the playhead inside a segment.");
    const x = rows[k],
      parts = splitRetimeAtClipTime({
        retime: { rate: x.rate, maintainPitch: true },
        splitClipTime: n - x.start,
      });
    const mid =
      x.rate + ((x.endRate - x.rate) * (n - x.start)) / (x.end - x.start);
    cuts([
      ...rows.slice(0, k),
      { ...x, end: n, rate: parts.left?.rate, endRate: mid, hold: 0 },
      { ...x, start: n, rate: mid, transition: "Cut" },
      ...rows.slice(k + 1),
    ]);
    setSel(k + 1);
  };
  const move = (e: any) => {
    const b = e.currentTarget.getBoundingClientRect();
    seek(place(c.start + ((c.end - c.start) * (e.clientX - b.left)) / b.width));
  };
  const beats = (analysis.energy || [])
    .map((n: number, k: number, a: number[]) =>
      n > (a[k - 1] || 0) * 1.6 && n > (a[k + 1] || 0) && n > 0.035
        ? k / 4
        : -1,
    )
    .filter((a: number) => a >= c.start && a < c.end)
    .slice(0, 50);
  const ripple = () => {
    const kept = rows.filter((_: any, j: number) => j !== i);
    const shifted = rippleShiftElements({
      elements: kept.map((v: Obj) => ({ ...v, startTime: v.start })),
      afterTime: r.end,
      shiftAmount: r.end - r.start,
    });
    cuts(
      shifted.map(({ startTime, ...v }: any) => ({
        ...v,
        sequenceStart: startTime,
      })),
    );
    setSel(Math.max(0, i - 1));
    seek(kept[Math.max(0, i - 1)].start);
  };
  const band = (label: string, els: Obj[], kind: string) => (
    <div className={"lane " + kind}>
      <small>{label}</small>
      <div onClick={move}>
        {els.map((x, k) => (
          <button
            key={k}
            title={x.name}
            onClick={(e) => {
              e.stopPropagation();
              seek(x.start);
              if (kind === "footage") setSel(k);
            }}
            style={{
              left: pct(x.start),
              width:
                Math.max(0.35, ((x.end - x.start) * 100) / (c.end - c.start)) +
                "%",
            }}
            className={i === k && kind === "footage" ? "chosen" : ""}
          >
            {x.name}
          </button>
        ))}
        <b style={{ left: pct(at) }} />
      </div>
    </div>
  );
  const knob = (
    name: string,
    k: string,
    min: number,
    max: number,
    step = 0.01,
  ) => (
    <Field
      name={name}
      value={
        t[k] ??
        (k === "outputRate"
          ? "Source"
          : (
              {
                camX: 0,
                camY: 0,
                camW: 23,
                camH: 32,
                gameX: 23,
                gameY: 20,
                gameW: 67,
                gameH: 71,
              } as Obj
            )[k])
      }
      min={min}
      max={max}
      step={step}
      set={(n: number) => update({ [k]: n })}
    />
  );
  const seg = (name: string, k: string, items: string[]) => (
    <Row name={name}>
      <Select
        items={items}
        value={
          t[k] ??
          (k === "outputRate"
            ? "Source"
            : (
                {
                  camX: 0,
                  camY: 0,
                  camW: 23,
                  camH: 32,
                  gameX: 23,
                  gameY: 20,
                  gameW: 67,
                  gameH: 71,
                } as Obj
              )[k])
        }
        set={(v) => update({ [k]: v })}
      />
    </Row>
  );
  const editItem = (key: string, index: number, o?: Obj) =>
    update({
      [key]: o
        ? t[key].map((v: Obj, k: number) => (index === k ? { ...v, ...o } : v))
        : t[key].filter((_: Obj, k: number) => index !== k),
    });
  return (
    <section className="oc">
      <div className="between wrap">
        <strong>OpenCut · Sequence</strong>
        <small>
          {t.layout} · {rate.toFixed(2)} fps · {total.toFixed(2)} s
        </small>
      </div>
      <div className="line wrap">
        <button onClick={split}>
          <Scissors />
          Split here
        </button>
        <button onClick={() => update({ markers: [...t.markers, place(at)] })}>
          <MapPin />
          Marker
        </button>
        <button onClick={() => update({ markers: beats })}>Find beats</button>
        <small>Snap</small>
        <Toggle label="Snap" on={snap} set={toggle} />
      </div>
      <details>
        <summary>Source markers & waveform</summary>
        <div className="tracks">
          {band(
            "Marks",
            t.markers.map((a: number) => ({
              start: a,
              end: a + 0.08,
              name: "•",
            })),
            "marks",
          )}
          {band(
            "Source",
            rows.map((x: Obj, j: number) => ({
              ...x,
              name: j + 1 + "  ·  " + x.rate.toFixed(2) + "×",
            })),
            "footage",
          )}
          {band(
            "Words",
            words.map((w: Obj) => ({ ...w, name: w.word })),
            "captions",
          )}
          {band(
            "Layers",
            t.overlays.map((o: Obj) => ({
              start: o.at,
              end: o.at + o.duration,
              name: o.title,
            })),
            "layers",
          )}
          {t.fx.length > 0 &&
            band(
              "FX",
              t.fx.map((x: Obj) => ({
                start: x.at,
                end: x.at + x.duration,
                name: x.kind + " · " + (x.text || ""),
              })),
              "markers",
            )}
          {(analysis.energy || []).length > 0 && (
            <div className="lane sounds">
              <small>Voice</small>
              <div onClick={move}>
                <svg
                  viewBox="0 0 190 26"
                  width="100%"
                  height="100%"
                  preserveAspectRatio="none"
                  aria-label="Dialogue waveform"
                  style={{ color: "var(--brand)" }}
                >
                  {Array.from({ length: 190 }, (_, i) => {
                    const k = Math.floor(
                      4 * (c.start + (i * (c.end - c.start)) / 190),
                    );
                    const y =
                      12 *
                      getBarFractionFromOutputAmplitude({
                        outputAmplitude:
                          (analysis.energy[k] || 0) * dBToLinear(t.dialogue),
                      });
                    return (
                      <rect
                        key={i}
                        x={i}
                        y={13 - y}
                        width={0.8}
                        height={Math.max(1, 2 * y)}
                        fill="currentColor"
                      />
                    );
                  })}
                </svg>
                <b style={{ left: pct(at) }} />
              </div>
            </div>
          )}
          {t.music &&
            band(
              "Music",
              [
                {
                  start: c.start,
                  end: c.end,
                  name:
                    (t.music.duck ? "Ducked · " : "") + t.music.gain + " dB",
                },
              ],
              "sounds",
            )}
          {band(
            "Audio",
            t.cues.map((o: Obj) => ({
              start: o.at,
              end: o.at + o.duration,
              name: o.kind,
            })),
            "sounds",
          )}
        </div>
      </details>
      <small>
        Source positions · cuts ripple on output. Preview plays the complete
        mix.
      </small>
      <div className="segment">
        {["Cuts", "Canvas", "Art", "FX", "Layers", "Cues", "Adjust"].map(
          (s) => (
            <button
              key={s}
              onClick={() => view(s)}
              className={page === s ? "active" : ""}
            >
              {s}
            </button>
          ),
        )}
      </div>
      {page === "Art" && (
        <Graphics
          {...{ t, update, at, c }}
          selected={art}
          select={selectGraphic}
        />
      )}
      {page === "Adjust" && (
        <>
          <h4>Picture & delivery</h4>
          <Row name="Canvas">
            <Select
              items={["9:16", "1:1", "16:9", "4:5"]}
              value={c.aspect}
              set={(aspect) => edit({ aspect })}
            />
          </Row>
          {seg("Size", "outputSize", ["720p", "1080p", "1440p", "2160p"])}
          {seg("Frame rate", "outputRate", [
            "Source",
            "24 fps",
            "25 fps",
            "30 fps",
            "50 fps",
            "60 fps",
          ])}
          <small>
            2160p requires extra RAM and encoding time. Upscaling cannot restore
            missing detail.
          </small>
          {seg("Rotate source", "rotation", ["0", "90", "180", "270"])}
          {knob("Brightness", "brightness", -0.5, 0.5)}
          {knob("Contrast", "contrast", 0.3, 2)}
          {knob("Saturation", "saturation", 0, 2.5)}
          {knob("Warmth", "temperature", -1, 1)}
          {knob("Sharpness", "sharpness", 0, 1.5)}
          <Row name="Stabilize">
            <Toggle
              label="Stabilize"
              on={t.stabilize}
              set={(stabilize) => update({ stabilize })}
            />
          </Row>
          <Row name="Clean dialogue">
            <Toggle
              label="Clean dialogue"
              on={t.cleanVoice}
              set={(cleanVoice) => update({ cleanVoice })}
            />
          </Row>
          <button
            onClick={() =>
              update({
                brightness: 0,
                contrast: 1,
                saturation: 1,
                temperature: 0,
                sharpness: 0,
                rotation: "0",
                stabilize: false,
                cleanVoice: false,
              })
            }
          >
            Reset adjustments
          </button>
        </>
      )}
      {page === "Cuts" && (
        <>
          <div className="line wrap">
            {rows.map((v: Obj, j: number) => (
              <button
                className={i === j ? "primary" : ""}
                key={j}
                onClick={() => {
                  setSel(j);
                  seek(v.start);
                }}
              >
                {j + 1} · {duration(v, t, rate).toFixed(2)}s
              </button>
            ))}
          </div>
          <div className="line wrap">
            <button
              disabled={at < c.start || at >= r.end}
              onClick={() => patch({ start: place(at) })}
            >
              Trim in
            </button>
            <button
              disabled={at <= r.start || at > c.end}
              onClick={() => patch({ end: place(at) })}
            >
              Trim out
            </button>
            <button
              disabled={!i || rows[i - 1].end > r.start + 0.01}
              onClick={() => {
                cuts([
                  ...rows.slice(0, i - 1),
                  { ...rows[i - 1], end: r.end, endRate: r.endRate },
                  ...rows.slice(i + 1),
                ]);
                setSel(i - 1);
              }}
            >
              Merge left
            </button>
            <button disabled={rows.length < 2} onClick={ripple}>
              Ripple delete
            </button>
          </div>
          <div className="line">
            <button disabled={!i} onClick={() => reorder(i - 1)}>
              Move earlier
            </button>
            <button
              disabled={i === rows.length - 1}
              onClick={() => reorder(i + 1)}
            >
              Move later
            </button>
          </div>
          <svg className="curve" viewBox="0 0 340 52">
            <path d="M0 32H340" stroke="currentColor" opacity=".22" />
            <polyline
              fill="none"
              stroke="currentColor"
              strokeWidth="3"
              points={Array.from({ length: 33 }, (_, n) => {
                let u = n / 32,
                  f =
                    t.ease === "Smooth"
                      ? getBezierPoint({
                          progress: u,
                          p0: 0,
                          p1: 0,
                          p2: 1,
                          p3: 1,
                        })
                      : u;
                return (
                  timelineTimeToSnappedPixels({ time: u * 6.8, zoomLevel: 1 }) +
                  "," +
                  (52 - 22 * (r.rate + (r.endRate - r.rate) * f))
                );
              }).join(" ")}
            />
          </svg>
          {["rate", "endRate", "hold", "fade"].map((k) => (
            <Field
              key={k}
              name={
                (
                  {
                    rate: "Start speed",
                    endRate: "End speed",
                    hold: "Freeze · s",
                    fade: "Transition · s",
                  } as Obj
                )[k]
              }
              min={k === "hold" || k === "fade" ? 0 : 0.5}
              max={k === "hold" ? 4 : k === "fade" ? 1 : 2}
              step={0.02}
              value={r[k] ?? 0}
              set={(n: number) => patch({ [k]: n })}
            />
          ))}
          <Row name="Transition">
            <Select
              value={r.transition}
              set={(transition) => patch({ transition })}
              items={
                i === 0
                  ? ["Cut", "Fade"]
                  : [
                      "Cut",
                      "Fade",
                      "Dissolve",
                      "Flash",
                      "Slip left",
                      "Slip right",
                      "Wipe up",
                      "Wipe down",
                      "Push up",
                      "Push down",
                      "Pixelate",
                      "Iris",
                      "Zoom",
                      "Diagonal",
                      "Shutter",
                      "Curtain",
                      "Smooth left",
                      "Smooth right",
                      "Radial",
                      "Luma",
                      "Squeeze",
                      "Tiles",
                      "Diamond",
                      "Blur",
                      "Noise",
                    ]
              }
            />
          </Row>
          {seg("Curve", "ease", ["Smooth", "Linear"])}
          <Row name="Reverse" info="Up to eight seconds">
            <Toggle
              label="Reverse"
              on={!!r.reverse}
              set={(reverse: boolean) => patch({ reverse })}
            />
          </Row>
          <button
            onClick={() =>
              patch({
                rate: 1,
                endRate: 1,
                hold: 0,
                transition: "Cut",
                reverse: false,
              })
            }
          >
            <RotateCcw />
            Reset speed & transition
          </button>
        </>
      )}
      {page === "Canvas" && (
        <>
          {seg("Composition", "canvasMode", ["Studio", "Fill"])}
          <small>
            Studio uses the split or camera layout in 9:16. Other aspect ratios
            use a full frame.
          </small>
          <Row name="Captions">
            <Toggle
              label="Show captions"
              on={t.captionsOn}
              set={(captionsOn) => update({ captionsOn })}
            />
          </Row>
          {seg("Layout", "layout", ["Reaction", "Interview"])}
          {seg("Source", "composition", [
            "Side by side",
            "Corner camera",
            "Full source",
          ])}
          {t.composition === "Side by side" && (
            <>
              {seg("Speaker", "side", ["Left", "Right"])}
              {knob("Panel split", "split", 20, 80, 1)}
            </>
          )}
          {t.composition === "Corner camera" && (
            <Framing {...{ t, update, at }} />
          )}
          {t.composition === "Corner camera" &&
            ["cam", "game"].map((key) => (
              <details key={key}>
                <summary>
                  {key === "cam" ? "Camera crop" : "Screen crop"} · %
                </summary>
                {["X", "Y", "W", "H"].map((field, i) => (
                  <div key={field}>
                    {knob(
                      ["Left", "Top", "Width", "Height"][i],
                      key + field,
                      i < 2 ? 0 : 10,
                      i < 2 ? 90 : 100,
                      0.1,
                    )}
                  </div>
                ))}
              </details>
            ))}
          {seg("Output rate", "outputRate", [
            "Source",
            "24 fps",
            "25 fps",
            "30 fps",
            "50 fps",
            "60 fps",
          ])}
          {knob("Camera zoom", "zoom", 1, 2)}
          {t.layout === "Reaction" ? (
            <>
              <Row name="Show face camera">
                <Toggle
                  label="Show face camera"
                  on={t.cameraOn}
                  set={(cameraOn: boolean) => update({ cameraOn })}
                />
              </Row>
              {t.cameraOn && (
                <>
                  {seg("Face camera", "mask", ["Circle", "Box", "Square"])}
                  <div className="anchors">
                    <small>Placement</small>
                    {[
                      ["Lower left", 4, 68],
                      ["Lower right", 96 - t.camera, 68],
                      ["Upper right", 96 - t.camera, 31],
                    ].map(([title, x, y]) => (
                      <button
                        key={title}
                        onClick={() => update({ cameraX: x, cameraY: y })}
                      >
                        {title}
                      </button>
                    ))}
                  </div>
                  {knob("Camera size", "camera", 12, 65, 1)}
                  {knob("Camera X", "cameraX", 0, 100 - t.camera, 0.5)}
                  {knob("Camera Y", "cameraY", 5, 95, 0.5)}
                </>
              )}
              {knob("Blur fill", "blur", 0, 28, 1)}
            </>
          ) : (
            knob("Speaker height", "panel", 36, 57, 1)
          )}
          <Row name="Show headline">
            <Toggle
              label="Show headline"
              on={t.title}
              set={(title: boolean) => update({ title })}
            />
          </Row>
          <input
            aria-label="Headline"
            value={c.hook}
            onChange={(e) => edit({ hook: e.target.value })}
          />
          {seg("Headline card", "headlineStyle", [
            "Spotlight",
            "Paper",
            "Ink",
            "Accent",
          ])}
          {knob("Headline size", "headlineSize", 65, 172, 1)}
          {knob("Headline Y", "headlineY", 10, 88, 0.5)}
          {knob("Card · 0 holds", "titleSeconds", 0, 12, 0.25)}
          <div
            className="typeSample"
            style={{
              fontFamily: t.captionFont,
              fontSize: Math.round((23 * t.captionSize) / 100),
            }}
          >
            <span
              style={{
                color: (
                  {
                    Gold: "#ffdd47",
                    Cyan: "#37eaff",
                    Lime: "#acff64",
                    Coral: "#ff8076",
                    White: "#fff",
                  } as Obj
                )[t.accent],
              }}
            >
              FIND
            </span>{" "}
            THE CUT
          </div>
          <Row name="Caption style">
            <Select label="Caption style" value={t.captionLook || "As edited"}
              items={["As edited","Default","Hormozi","MrBeast","Minimal","TikTok","Neon","Podcast"]}
              set={(look:string)=>{
                const spec:Obj = {
                  Default:["Impact",100,"Pop","FFFFFF","47DDFF"],
                  Hormozi:["Arial Black",103,"Pop","FFFFFF","63FF47"],
                  MrBeast:["Impact",122,"Bounce","36F6FF","4848FF"],
                  Minimal:["Segoe UI",79,"Fade","FFFFFF","FFFFFF"],
                  TikTok:["Arial Black",98,"Pop","FFFFFF","A734FF"],
                  Neon:["Bahnschrift",107,"Spring","FFFF58","FF41FF"],
                  Podcast:["Verdana",89,"Fade","FFFFFF","FFE099"],
                };
                if(!spec[look])return update({captionLook:undefined});
                const [captionFont,captionSize,motion,captionBase,captionActive]=spec[look];
                update({captionLook:look,captionsOn:true,captionFont,captionSize,motion,captionBase,captionActive});
              }}/>
          </Row>
          {seg("Font", "captionFont", [
            "Impact",
            "Arial Black",
            "Bahnschrift",
            "Segoe UI",
            "Verdana",
          ])}
          {seg("Active word", "accent", [
            "Cyan",
            "Gold",
            "Lime",
            "Coral",
            "White",
          ])}
          {knob("Outline", "outline", 1, 14, 1)}
          {knob("Caption Y", "captionY", 15, 88, 1)}
          {knob("Caption size %", "captionSize", 60, 200, 1)}
          {seg("Words", "motion", [
            "Still",
            "Pop",
            "Bounce",
            "Fade",
            "Tilt",
            "Stretch",
            "Flip",
            "Roll",
            "Stamp",
            "Focus",
            "Spring",
            "Elastic",
            "Drift",
            "Blink",
          ])}
          {seg("Color", "style", ["Natural", "Warm", "Vivid", "Mono"])}
          {knob("Strength", "intensity", 0, 100, 1)}
          {knob("Fade in", "intro", 0, 3, 0.1)}
          {knob("Fade out", "outro", 0, 3, 0.1)}
          <button
            onClick={() =>
              update({
                style: "Natural",
                overlayStyle: "None",
                chromatic: 0,
                motionBlur: false,
                intensity: 40,
                zoom: 1,
                mask: "Square",
                intro: 0,
                outro: 0,
              })
            }
          >
            Reset look
          </button>
        </>
      )}
      {page === "FX" && (
        <>
          {seg("Overlay", "overlayStyle", [
            "None",
            "Film grain",
            "Cinema",
            "Neon",
            "Postcard",
            "Scanlines",
            "Grid",
            "Vignette",
            "Projector",
            "VHS",
            "Ice",
          ])}
          {knob("Chromatic · px", "chromatic", 0, 12, 1)}
          <Row name="Motion blur">
            <Toggle
              label="Motion blur"
              on={t.motionBlur}
              set={(motionBlur) => update({ motionBlur })}
            />
          </Row>
          {seg("Tag motion", "tagMotion", [
            "Still",
            "Bounce",
            "Tilt",
            "Stretch",
            "Flip",
            "Roll",
            "Stamp",
            "Focus",
            "Spring",
            "Elastic",
            "Drift",
            "Blink",
          ])}
          <div className="line wrap">
            <strong>At {at.toFixed(2)} s</strong>
            <span className="grow" />
            {[
              "Punch",
              "Tag",
              "Flash",
              "Chromatic",
              "Mono",
              "Soften",
              "Glow",
              "Invert",
              "Speed lines",
            ].map((kind) => (
              <button
                key={kind}
                disabled={t.fx.length >= 16}
                onClick={() =>
                  update({
                    fx: [
                      ...t.fx,
                      {
                        at: place(at),
                        text:
                          kind === "Tag"
                            ? (
                                words.find((w: Obj) => w.start >= at)?.word ||
                                ""
                              ).toUpperCase()
                            : "",
                        duration:
                          kind === "Tag" ? 0.85 : kind === "Punch" ? 0.5 : 0.16,
                        kind,
                      },
                    ],
                  })
                }
              >
                + {kind}
              </button>
            ))}
          </div>
          <small>
            Punch briefly zooms into the picture. Tag animates a short overlay
            above it. Use Cues for sound.
          </small>
          {knob("Punch zoom", "punchZoom", 1.01, 1.2, 0.01)}
          {t.fx.map((x: Obj, j: number) => (
            <section className="fxItem" key={j}>
              <div className="line">
                <button onClick={() => seek(x.at)}>
                  {x.kind} · {x.at.toFixed(2)} s
                </button>
                <span className="grow" />
                <Toggle
                  label="Effect on"
                  on={!x.mute}
                  set={(on: boolean) => editItem("fx", j, { mute: !on })}
                />
                <button
                  aria-label="Remove effect"
                  onClick={() => editItem("fx", j)}
                >
                  <Trash2 />
                </button>
              </div>
              {x.kind === "Tag" && (
                <input
                  aria-label="Animated overlay"
                  maxLength={22}
                  value={x.text}
                  onChange={(e) => editItem("fx", j, { text: e.target.value })}
                />
              )}
              <Row name="Source seconds">
                <input
                  type="number"
                  min={c.start}
                  max={c.end}
                  step={0.01}
                  value={x.at}
                  onChange={(e) => editItem("fx", j, { at: +e.target.value })}
                />
              </Row>
              <Field
                name="Duration"
                min={0.15}
                max={3}
                step={0.01}
                value={x.duration}
                set={(v: number) => editItem("fx", j, { duration: v })}
              />
            </section>
          ))}
        </>
      )}
      {page === "Layers" && (
        <>
          <button
            onClick={() =>
              update({ keys: [...t.keys, { at: place(at), x: 50 }] })
            }
          >
            Add focus keyframe
          </button>
          {t.keys.map((key: Obj, j: number) => (
            <Row key={j} name={time(key.at)}>
              <input
                aria-label="Horizontal focus"
                type="range"
                value={key.x}
                onChange={(e) => editItem("keys", j, { x: +e.target.value })}
              />
              <button onClick={() => editItem("keys", j)}>
                <Trash2 />
              </button>
            </Row>
          ))}
          <h4>Media bin</h4>
          <button
            disabled={t.overlays.length >= 6}
            onClick={() => choose("layer")}
          >
            <Plus />
            Video or image at playhead
          </button>
          {data.projects.map((m: Obj) => (
            <Row name={m.title} key={m.id}>
              <button
                disabled={t.overlays.length >= 6}
                onClick={() =>
                  update({
                    overlays: [
                      ...t.overlays,
                      {
                        path: m.path,
                        title: m.title,
                        at: place(at),
                        duration: Math.min(3, m.duration),
                        width: 38,
                        x: 58,
                        y: 56,
                      },
                    ],
                  })
                }
              >
                Overlay
              </button>
            </Row>
          ))}
          {t.overlays.map((o: Obj, j: number) => (
            <div key={j}>
              <Row name={o.title}>
                <button onClick={() => editItem("overlays", j)}>
                  <Trash2 />
                </button>
              </Row>
              <Row name="Remove color">
                <Select
                  items={["Off", "Green", "Blue", "Black"]}
                  value={o.keyColor || "Off"}
                  set={(keyColor) => editItem("overlays", j, { keyColor })}
                />
              </Row>
              <Row name="Rotation">
                <Select
                  items={["0", "90", "180", "270"]}
                  value={o.rotation || "0"}
                  set={(rotation) => editItem("overlays", j, { rotation })}
                />
              </Row>
              <Field
                name="Opacity"
                min={0}
                max={100}
                value={o.opacity ?? 100}
                set={(opacity: number) => editItem("overlays", j, { opacity })}
              />
              <Field
                name="Crop edges %"
                min={0}
                max={39}
                value={o.crop || 0}
                set={(crop: number) => editItem("overlays", j, { crop })}
              />
              {!/\.(jpe?g|png|webp)$/i.test(o.path) && (
                <>
                  <Field
                    name="Source in"
                    min={0}
                    step={0.1}
                    max={Math.max(c.end, 300)}
                    value={o.offset || 0}
                    set={(offset: number) =>
                      editItem("overlays", j, { offset })
                    }
                  />
                  <Row name="Layer audio">
                    <Select
                      items={["Mute", "Mix", "Replace"]}
                      value={o.audio || "Mute"}
                      set={(audio) => editItem("overlays", j, { audio })}
                    />
                  </Row>
                  {o.audio && o.audio !== "Mute" && (
                    <Field
                      name="Level · dB"
                      min={-60}
                      max={6}
                      value={o.gain ?? 0}
                      set={(gain: number) => editItem("overlays", j, { gain })}
                    />
                  )}
                  <button
                    onClick={() =>
                      editItem("overlays", j, {
                        width: 100,
                        x: 0,
                        y: 0,
                        fill: true,
                      })
                    }
                  >
                    Fill frame
                  </button>
                  <button
                    onClick={() =>
                      editItem("overlays", j, {
                        fill: false,
                        width: 38,
                        x: 55,
                        y: 35,
                      })
                    }
                  >
                    Inset
                  </button>
                </>
              )}
              {["at", "duration", "width", "x", "y"].map((k) => (
                <Field
                  key={k}
                  name={k}
                  min={
                    k === "at"
                      ? c.start
                      : k === "duration"
                        ? 0.1
                        : k === "width"
                          ? 10
                          : 0
                  }
                  max={
                    k === "at"
                      ? c.end
                      : k === "duration"
                        ? c.end - c.start
                        : 100
                  }
                  step={0.1}
                  value={o[k]}
                  set={(n: number) => editItem("overlays", j, { [k]: n })}
                />
              ))}
            </div>
          ))}
        </>
      )}
      {page === "Cues" && (
        <>
          <Library {...{ t, update, at }} />
          {knob("Dialogue · dB", "dialogue", -60, 9, 1)}
          {seg("Sound effects", "soundMix", ["Punchy", "Soft", "Off"])}
          <small>
            Punchy boosts the built-in cues by 10 dB before the limiter.
            Recordings and narration keep their own level.
          </small>
          <div className="line wrap">
            {["Impact", "Whoosh", "Pop"].map((kind) => (
              <button
                key={kind}
                disabled={t.cues.length >= 32}
                onClick={() =>
                  update({
                    cues: [
                      ...t.cues,
                      {
                        at: place(at),
                        kind,
                        duration: 0.28,
                        fade: 0.18,
                        gain: -20,
                        mute: false,
                      },
                    ],
                  })
                }
              >
                + {kind}
              </button>
            ))}
          </div>
          {t.cues.map((o: Obj, j: number) => (
            <div key={j}>
              <Row name={o.kind} info={o.path?.split("\\").pop()}>
                <button onClick={() => seek(o.at)}>{o.at.toFixed(2)} s</button>
                <button
                  onClick={() => {
                    window.dispatchEvent(
                      new CustomEvent("pickcue", { detail: j }),
                    );
                    choose("voice");
                  }}
                >
                  Replace
                </button>
                <button onClick={() => editItem("cues", j)}>
                  <Trash2 />
                </button>
              </Row>
              <Row name="Mute">
                <Toggle
                  label="Mute cue"
                  on={o.mute}
                  set={(mute: boolean) => editItem("cues", j, { mute })}
                />
              </Row>
              <Row name="Source seconds">
                <input
                  type="number"
                  step=".01"
                  min={c.start}
                  max={c.end}
                  value={o.at}
                  onChange={(e) => editItem("cues", j, { at: +e.target.value })}
                />
              </Row>
              {["gain", "duration", "fade", ...(o.path ? ["offset"] : [])].map(
                (k) => (
                  <Field
                    key={k}
                    name={
                      k === "gain"
                        ? "Level · dB"
                        : k === "offset"
                          ? "Source in"
                          : k
                    }
                    value={o[k] ?? 0}
                    min={k === "gain" ? -60 : 0}
                    max={k === "gain" ? 6 : k === "fade" ? 2 : c.end - c.start}
                    step={k === "gain" ? 1 : 0.02}
                    set={(n: number) => editItem("cues", j, { [k]: n })}
                  />
                ),
              )}
            </div>
          ))}
        </>
      )}
    </section>
  );
}
