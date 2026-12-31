import { useRef, useState } from "react";
import {
  Film,
  Music,
  Type,
  Shapes,
  Sparkles,
  Blend,
  SlidersHorizontal,
  Palette,
  Scissors,
  Plus,
  Trash2,
  Magnet,
  ZoomIn,
  ZoomOut,
  FolderOpen,
} from "lucide-react";
import { choose, media, Obj, toast, time, Toggle } from "./client";
import { resolveTimelineSnap } from "./opencut/timeline/snapping/resolve";
import { splitRetimeAtClipTime } from "./opencut/retime/split";
const tabs = [
  ["Media", Film],
  ["Text", Type],
  ["Shapes", Shapes],
  ["Music", Music],
  ["FX", Sparkles],
  ["Cuts", Blend],
  ["Looks", Palette],
  ["Adjust", SlidersHorizontal],
] as const;
const pages = [
  "Layers",
  "Art",
  "Art",
  "Cues",
  "FX",
  "Cuts",
  "Canvas",
  "Adjust",
];
const looks = [
  ["Clean", "Natural", "None", "Still", "Paper", "White", "Segoe UI", "bed03"],
  ["Hype", "Vivid", "Neon", "Elastic", "Spotlight", "Cyan", "Impact", "bed04"],
  [
    "Sunroom",
    "Warm",
    "Film grain",
    "Fade",
    "Paper",
    "Gold",
    "Bahnschrift",
    "bed05",
  ],
  ["Studio", "Mono", "Cinema", "Focus", "Ink", "White", "Arial Black", "bed01"],
  ["Arcade", "Vivid", "VHS", "Stretch", "Accent", "Lime", "Impact", "bed06"],
  [
    "Noir",
    "Mono",
    "Vignette",
    "Fade",
    "Spotlight",
    "White",
    "Bahnschrift",
    "bed01",
  ],
  ["Analog", "Warm", "Projector", "Focus", "Ink", "Gold", "Segoe UI", "bed05"],
  [
    "Rush",
    "Vivid",
    "Scanlines",
    "Tilt",
    "Spotlight",
    "Coral",
    "Impact",
    "bed04",
  ],
  [
    "Sprout",
    "Natural",
    "Postcard",
    "Spring",
    "Accent",
    "Lime",
    "Arial Black",
    "bed02",
  ],
  ["Frost", "Natural", "Ice", "Flip", "Ink", "Cyan", "Verdana", "bed03"],
  [
    "Meridian",
    "Warm",
    "Cinema",
    "Zoom",
    "Spotlight",
    "Gold",
    "Impact",
    "bed06",
  ],
  [
    "Bubble",
    "Vivid",
    "None",
    "Bounce",
    "Paper",
    "Coral",
    "Arial Black",
    "bed02",
  ],
];
const transitions = [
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
];
export function Shelf({ t, patch, p, at, open, cut, pick, graphic }: any) {
  const [tab, T] = useState(0);
  function category(i: number) {
    T(i);
    open(pages[i]);
  }
  function drop(target: string, title: string) {
    return (
      <button
        className="dropTile"
        data-drop={"drop-" + target}
        onClick={() => choose(target)}
      >
        <Plus />
        {title}
      </button>
    );
  }
  return (
    <section className="shelf">
      <div className="shelfbar">
        {tabs.map(([key, Icon], i) => (
          <button
            key={key}
            title={key}
            className={i === tab ? "active" : ""}
            onClick={() => category(i)}
          >
            <Icon />
            {key}
          </button>
        ))}
      </div>
      {tab === 0 && (
        <>
          <div className="between">
            <strong>Media bin</strong>
            <button title="Import footage" onClick={() => choose("files")}>
              <FolderOpen />
            </button>
          </div>
          <img src={media("cover", p.id)} alt="Source thumbnail" />
          <small>{p.title}</small>
          {drop("layer", "Drop video or image")}
          {drop("sound", "Drop audio clip")}
          {drop("music", "Drop background music")}
        </>
      )}
      {tab === 1 && (
        <>
          <strong>Text styles</strong>
          {["Title", "Subtitle", "Label", "Impact", "Quote", "Lower third"].map(
            (name, i) => (
              <button
                className={"textChoice text" + i}
                key={name}
                onClick={() => graphic(name, i)}
              >
                {name}
              </button>
            ),
          )}
        </>
      )}
      {tab === 2 && (
        <>
          <strong>Vector tools</strong>
          <small>
            Choose a shape in Art. Draw your own with Pen or import an SVG
            outline. Drag the layer on the guide.
          </small>
          {drop("layer", "Add image or video")}
        </>
      )}
      {tab === 3 && (
        <>
          <strong>Music &amp; sound</strong>
          {drop("music", "Your music")}
          {drop("sound", "Audio or MP4")}
          {t.music && (
            <>
              <label>
                Music · {t.music.gain} dB
                <input
                  type="range"
                  aria-label="Background volume"
                  min="-60"
                  max="6"
                  value={t.music.gain}
                  onChange={(e) =>
                    patch({ music: { ...t.music, gain: +e.target.value } })
                  }
                />
              </label>
              <Toggle
                label="Duck background"
                on={t.music.duck}
                set={(duck) => patch({ music: { ...t.music, duck } })}
              />
              <small>Duck under dialogue</small>
            </>
          )}
          <small>
            Audition sounds in Cues. Drag the edge of an audio clip to change
            its duration.
          </small>
        </>
      )}
      {tab === 4 && (
        <>
          <strong>Overlay looks</strong>
          <div className="sampleTiles">
            {[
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
            ].map((x, i) => (
              <button
                key={x}
                onClick={() => patch({ overlayStyle: x })}
                className={x === t.overlayStyle ? "active" : ""}
              >
                <i
                  className={"style" + i}
                  style={{
                    backgroundImage: "url(" + media("cover", p.id) + ")",
                  }}
                />
                {x}
              </button>
            ))}
          </div>
        </>
      )}
      {tab === 5 && (
        <>
          <strong>Transitions</strong>
          <small>Apply to the beginning of the selected cut</small>
          <div className="line wrap">
            {t.cuts.map((_: any, i: number) => (
              <button
                key={i}
                className={cut === i ? "primary" : ""}
                onClick={() => pick(i)}
              >
                {i + 1}
              </button>
            ))}
          </div>
          <div className="sampleTiles">
            {transitions.map((x, i) => (
              <button
                key={x}
                className={t.cuts[cut]?.transition === x ? "active" : ""}
                disabled={!cut && i > 1}
                onClick={() =>
                  patch({
                    cuts: t.cuts.map((v: Obj, k: number) =>
                      k === cut
                        ? {
                            ...v,
                            transition: x,
                            fade: Math.max(0.18, v.fade || 0),
                          }
                        : v,
                    ),
                  })
                }
              >
                <i className={"trans trans" + (i % 6)} />
                {x}
              </button>
            ))}
          </div>
        </>
      )}
      {tab === 6 && (
        <>
          <strong>Style templates</strong>
          <small>
            Applies type, color, motion and a music bed. Undo to restore.
          </small>
          <div className="sampleTiles">
            {looks.map(
              (
                [
                  label,
                  style,
                  overlayStyle,
                  motion,
                  headlineStyle,
                  accent,
                  captionFont,
                  asset,
                ],
                i,
              ) => (
                <button
                  key={label}
                  onClick={() =>
                    patch({
                      style,
                      overlayStyle,
                      motion: motion === "Zoom" ? "Stamp" : motion,
                      headlineStyle,
                      accent,
                      captionFont,
                      intensity: 60,
                      music: { asset, gain: -15, duck: true },
                    })
                  }
                >
                  <i
                    style={{
                      backgroundImage: "url(" + media("cover", p.id) + ")",
                      fontFamily: captionFont,
                    }}
                    className={"style" + i}
                  >
                    Aa
                  </i>
                  {label}
                </button>
              ),
            )}
          </div>
        </>
      )}
      {tab === 7 && (
        <>
          <strong>Finishing</strong>
          <small>
            Set color, sharpness, rotation, output resolution and voice cleanup
            in Adjust. Preview renders effects from the original footage.
          </small>
        </>
      )}
    </section>
  );
}
const fmt = (n: number) => Math.round(n * 1000) / 1000;
export function Tracks({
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
}: any) {
  const [zoom, Z] = useState(1),
    [snap, S] = useState(true),
    [selection, Q] = useState<{ key: string; index: number }>({
      key: "cuts",
      index: 0,
    });
  const drag = useRef<any>(null),
    length = c.end - c.start;
  const rows: [string, string, string][] = [
    ["cuts", "Video", ""],
    ["overlays", "Layers", "drop-layer"],
    ["graphics", "Text + art", ""],
    ["fx", "FX", ""],
    ["cues", "Sound", "drop-sound"],
    ["music", "Music", "drop-music"],
  ];
  const pct = (x: number) =>
    Math.max(0, Math.min(100, ((x - c.start) / length) * 100)) + "%";
  const pos = (x: number) => Math.max(c.start, Math.min(c.end, x));
  function snapped(n: number) {
    const times = [
      at,
      ...t.markers,
      ...t.cuts.flatMap((r: Obj) => [r.start, r.end]),
    ];
    return fmt(
      pos(
        snap
          ? resolveTimelineSnap({
              targetTime: n,
              maxSnapDistance: 0.095,
              snapPoints: times.map((time) => ({
                time,
                type: "bookmark" as const,
              })),
            }).snappedTime
          : n,
      ),
    );
  }
  function select(key: string, index: number, row: Obj) {
    Q({ key, index });
    if (key === "cuts") pick(index);
    if (key === "graphics") selectGraphic(index);
    open(
      (
        {
          cuts: "Cuts",
          overlays: "Layers",
          graphics: "Art",
          fx: "FX",
          cues: "Cues",
          music: "Cues",
        } as Obj
      )[key],
    );
    seek(row.start ?? row.at ?? c.start);
  }
  const key = selection.key,
    i = key === "cuts" ? cut : selection.index,
    chosen = t[key]?.[i];
  function split() {
    if (!chosen || key === "music") return;
    const source = key === "cuts",
      a = source ? chosen.start : chosen.at,
      b = source ? chosen.end : a + chosen.duration;
    if (at <= a + 0.06 || at >= b - 0.06)
      return toast("Seek inside the selected block to split.");
    if (
      t[key].length >=
      ({ cuts: 20, overlays: 6, graphics: 24, cues: 32, fx: 16 } as Obj)[key]
    )
      return toast("This track has reached its layer limit.");
    const left = { ...chosen },
      right = { ...chosen };
    if (source) {
      const part = splitRetimeAtClipTime({
        retime: { rate: chosen.rate, maintainPitch: true },
        splitClipTime: at - a,
      });
      const mid =
        chosen.rate + ((chosen.endRate - chosen.rate) * (at - a)) / (b - a);
      Object.assign(left, {
        rate: part.left?.rate,
        end: at,
        endRate: mid,
        hold: 0,
      });
      Object.assign(right, { start: at, rate: mid, transition: "Cut" });
    } else {
      left.duration = at - a;
      right.at = at;
      right.duration = b - at;
      right.offset = (chosen.offset || 0) + (at - a) * (chosen.pitch || 1);
    }
    const arr = [...t[key]];
    arr.splice(i, 1, left, right);
    patch({ [key]: arr });
    select(key, i + 1, right);
  }
  function trimOrDrag(e: any) {
    const d = drag.current;
    if (!d) return;
    const delta = ((e.clientX - d.x) * length) / d.width;
    if (Math.abs(e.clientX - d.x) < 2) return;
    let a = d.a,
      b = d.b;
    if (d.mode === "left") a = Math.min(b - 0.1, snapped(a + delta));
    else if (d.mode === "right") b = Math.max(a + 0.1, snapped(b + delta));
    else {
      a = Math.min(c.end - (b - a), snapped(a + delta));
      b = a + d.b - d.a;
    }
    d.next =
      d.key === "cuts"
        ? { start: fmt(a), end: fmt(b) }
        : {
            at: fmt(a),
            duration: fmt(b - a),
            offset:
              d.mode === "left"
                ? Math.max(
                    0,
                    (d.row.offset || 0) + (a - d.a) * (d.row.pitch || 1),
                  )
                : d.row.offset,
          };
    e.currentTarget.style.left = pct(a);
    e.currentTarget.style.width =
      Math.max(0.35, ((b - a) * 100) / length) + "%";
  }
  function finish(e: any) {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (!d.next) return select(d.key, d.index, d.row);
    const next = { ...d.row, ...d.next };
    patch({
      [d.key]: t[d.key].map((v: Obj, k: number) => (k === d.index ? next : v)),
    });
    select(d.key, d.index, next);
  }
  const del = () => {
    if (key === "music") patch({ music: null });
    else if (chosen) {
      patch({ [key]: t[key].filter((_: any, j: number) => j !== i) });
      if (key === "cuts") pick(0);
      Q({ key: "cuts", index: 0 });
    }
  };
  const peaks = Array.from(
    { length: 190 },
    (_, k) =>
      analysis.energy?.[Math.floor((c.start + (k * length) / 190) * 4)] || 0,
  );
  const peak = Math.max(...peaks, 0.001);
  return (
    <section className="rack">
      <div className="line wrap">
        <strong>Timeline</strong>
        <code>
          {time(at)}.{String(Math.floor(at * 100) % 100).padStart(2, "0")}
        </code>
        <button onClick={split} disabled={!chosen}>
          <Scissors />
          Split
        </button>
        <button
          aria-label="Delete selected block"
          onClick={del}
          disabled={key === "cuts" && t.cuts.length === 1}
        >
          <Trash2 />
        </button>
        <button
          className={snap ? "primary" : ""}
          title="Toggle snapping"
          onClick={() => S(!snap)}
        >
          <Magnet />
        </button>
        <small>Drag blocks or trim edges · source time</small>
        <span className="grow" />
        <button title="Zoom out" onClick={() => Z(Math.max(1, zoom / 2))}>
          <ZoomOut />
        </button>
        <small>{zoom}×</small>
        <button title="Zoom in" onClick={() => Z(Math.min(16, zoom * 2))}>
          <ZoomIn />
        </button>
      </div>
      <div className="rackScroll">
        <div style={{ width: zoom * 100 + "%" }}>
          <div className="rackRow">
            <small>Source</small>
            <div
              className="ruler"
              onPointerDown={(e) => {
                e.currentTarget.setPointerCapture(e.pointerId);
                const r = e.currentTarget.getBoundingClientRect();
                seek(pos(c.start + (length * (e.clientX - r.left)) / r.width));
              }}
              onPointerMove={(e) => {
                if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
                const r = e.currentTarget.getBoundingClientRect();
                seek(pos(c.start + (length * (e.clientX - r.left)) / r.width));
              }}
            >
              {Array.from({ length: zoom * 9 }, (_, k) => (
                <small key={k}>
                  {time(c.start + (k * length) / (9 * zoom))}
                </small>
              ))}
            </div>
          </div>
          {rows.map(([key, label, drop]) => {
            const assets: Obj[] =
              key === "music"
                ? t.music
                  ? [
                      {
                        ...t.music,
                        at: c.start,
                        duration: length,
                        kind: "Music · " + t.music.gain + " dB",
                      },
                    ]
                  : []
                : t[key] || [];
            const ends: number[] = [];
            const blocks = assets
              .map((row, index) => ({ row, index }))
              .sort(
                (a, b) => (a.row.start ?? a.row.at) - (b.row.start ?? b.row.at),
              )
              .map(({ row, index }) => {
                const a = key === "cuts" ? row.start : row.at,
                  b = key === "cuts" ? row.end : a + row.duration;
                let line = ends.findIndex((v) => v <= a + 0.00001);
                if (line < 0) line = ends.length;
                ends[line] = b;
                return { row, index, a, b, line };
              });
            return (
              <div
                className={"rackRow rack-" + key}
                key={key}
                data-drop={drop || undefined}
              >
                <small>{label}</small>
                <div
                  className="bed"
                  style={{ height: Math.max(1, ends.length) * 29 }}
                  onClick={(e) => {
                    const r = e.currentTarget.getBoundingClientRect();
                    seek(
                      pos(c.start + (length * (e.clientX - r.left)) / r.width),
                    );
                  }}
                >
                  {!assets.length && drop && (
                    <small>Drop {label.toLowerCase()} here</small>
                  )}
                  {blocks.map(({ row, index, a, b, line }) => (
                    <button
                      key={index}
                      data-track={key}
                      aria-label={label + " " + (index + 1)}
                      title={label + " " + (index + 1) + " · " + fmt(a) + "s"}
                      className={
                        selection.key === key &&
                        (key === "cuts" ? cut : selection.index) === index
                          ? "block chosen"
                          : "block"
                      }
                      style={{
                        top: line * 29 + 1,
                        left: pct(a),
                        width: Math.max(0.35, ((b - a) * 100) / length) + "%",
                      }}
                      onClick={(e) => e.stopPropagation()}
                      onPointerDown={(e) => {
                        e.stopPropagation();
                        if (key === "music") {
                          select(key, index, row);
                          return;
                        }
                        e.currentTarget.setPointerCapture(e.pointerId);
                        drag.current = {
                          x: e.clientX,
                          width:
                            e.currentTarget.parentElement!.getBoundingClientRect()
                              .width,
                          key,
                          row,
                          index,
                          a,
                          b,
                          mode: (e.target as HTMLElement).dataset.edge,
                        };
                      }}
                      onPointerMove={trimOrDrag}
                      onPointerUp={finish}
                      onPointerCancel={(e) => {
                        drag.current = null;
                        e.currentTarget.style.left = pct(a);
                        e.currentTarget.style.width =
                          ((b - a) * 100) / length + "%";
                      }}
                    >
                      {key === "cuts" && (
                        <svg viewBox="0 0 190 20" preserveAspectRatio="none">
                          {peaks.map((v, j) => (
                            <rect
                              key={j}
                              x={j}
                              width={0.7}
                              y={10 - (10 * v) / peak}
                              height={Math.max(1, (20 * v) / peak)}
                            />
                          ))}
                        </svg>
                      )}
                      {key !== "music" && <i data-edge="left" />}
                      <span>
                        {key === "cuts"
                          ? index + 1 + " · " + row.rate.toFixed(2) + "×"
                          : row.kind === "Text"
                            ? row.text
                            : row.title || row.kind}
                      </span>
                      {key !== "music" && <i data-edge="right" />}
                    </button>
                  ))}
                  <em style={{ left: pct(at) }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
