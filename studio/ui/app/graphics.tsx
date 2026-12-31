import React, { useRef, useState } from "react";
import {
  buildPolygonVertices,
  starVertices,
} from "./opencut/graphics/vertices";
import { Field, Row, Toggle, Select, Obj, toast } from "./client";
import { Copy, Trash2, Pencil, Type } from "lucide-react";
type P = { x: number; y: number };
const round = (v: number) => Math.round(v * 10) / 10;
function xy(str: string): P[] {
  return str.split(" ").map((v) => {
    const [x, y] = v.split(",").map(Number);
    return { x, y };
  });
}
const poly = (sides: number) =>
  buildPolygonVertices({ sides, centerX: 50, centerY: 50, radius: 50 });
const preset: Record<string, P[]> = {
  Arrow: xy("0,37 58,37 58,10 100,50 58,90 58,63 0,63"),
  Circle: poly(60),
  Star: starVertices(5),
  Burst: starVertices(12, 0.69),
  Box: xy("0,0 100,0 100,100 0,100"),
  Bolt: xy("38,0 91,0 60,39 91,39 13,100 37,57 8,57"),
  Bubble: xy("0,8 100,8 100,72 45,72 19,97 22,72 0,72"),
  Diamond: poly(4),
  Hexagon: poly(6),
  Pointer: xy("10,0 90,57 59,59 77,91 60,100 41,62 14,89"),
  Check: xy("0,50 14,35 39,61 86,10 100,24 39,91"),
  Heart: Array.from({ length: 64 }, (_, i) => {
    const t = (i * Math.PI) / 32;
    return {
      x: 50 + 49 * Math.sin(t) ** 3,
      y:
        42 -
        (13 * Math.cos(t) -
          5 * Math.cos(2 * t) -
          2 * Math.cos(3 * t) -
          Math.cos(4 * t)) *
          3.24,
    };
  }),
  Chevron: xy("10,0 42,0 90,50 42,100 10,100 58,50"),
  Plus: xy(
    "34,0 66,0 66,34 100,34 100,66 66,66 66,100 34,100 34,66 0,66 0,34 34,34",
  ),
  Triangle: poly(3),
  Octagon: poly(8),
  Pentagon: poly(5),
  Spark: starVertices(4, 0.25),
  Seal: starVertices(10, 0.8),
  Ribbon: xy("0,15 100,15 83,50 100,85 0,85 17,50"),
  Play: xy("10,0 100,50 10,100"),
  Crown: xy("5,24 29,46 50,6 71,46 95,24 83,89 17,89"),
  Flag: xy("0,0 100,0 73,31 100,62 10,62 10,100 0,100"),
  Pin: xy("50,100 13,47 10,27 24,8 50,0 76,8 90,27 87,47"),
  Octostar: starVertices(8),
  Sun: starVertices(12, 0.83),
  Flare: starVertices(6, 0.28),
  Badge: poly(10),
};
const points = (path: P[]) =>
  path.map((a) => round(a.x) + "," + round(a.y)).join(" ");
const unit = (v: number) => Math.max(0, Math.min(100, round(v)));
export function Graphics({ t, update, at, c, selected, select }: any) {
  const list: Obj[] = t.graphics || [],
    g = list[selected];
  const [pen, draw] = useState<P[]>([]),
    [drawing, D] = useState(false);
  const move = useRef<any>(null),
    svg = useRef<SVGSVGElement>(null);
  function add(kind: string, pts?: P[]) {
    if (list.length >= 24) return toast("Use up to 24 graphics.");
    const v = {
      kind,
      points: pts || preset[kind],
      text: "Your text",
      at: Math.min(c.end - 0.1, Math.max(at, c.start)),
      duration: 2,
      x: 50,
      y: 42,
      width: kind === "Text" ? 50 : 22,
      ratio: 100,
      fill: kind === "Text" ? "#ffffff" : "#ffe360",
      stroke: "#101820",
      outline: 4,
      alpha: 100,
      angle: 0,
      hollow: false,
      animation: "Pop",
      font: "Impact",
    };
    update({ graphics: [...list, v] });
    select(list.length);
  }
  const patch = (o: Obj) =>
    update({
      graphics: list.map((item, i) =>
        i === selected ? { ...item, ...o } : item,
      ),
    });
  function location(e: React.PointerEvent) {
    const b = svg.current!.getBoundingClientRect();
    return {
      x: unit(((e.clientX - b.left) * 100) / b.width),
      y: unit(((e.clientY - b.top) * 100) / b.height),
    };
  }
  function finish(pts: P[], kind: string) {
    if (pts.length < 3) return toast("Place at least three points.");
    const xs = pts.map((p) => p.x),
      ys = pts.map((p) => p.y),
      left = Math.min(...xs),
      top = Math.min(...ys),
      width = Math.max(1, Math.max(...xs) - left),
      height = Math.max(1, Math.max(...ys) - top);
    add(
      kind,
      pts.map((p) => ({
        x: unit(((p.x - left) * 100) / width),
        y: unit(((p.y - top) * 100) / height),
      })),
    );
    draw([]);
    D(false);
  }
  async function importPath(f: File) {
    try {
      if (f.size > 512000) throw Error();
      const doc = new DOMParser().parseFromString(
        await f.text(),
        "image/svg+xml",
      );
      const data = doc.querySelector("path")?.getAttribute("d");
      if (
        !data ||
        data.length > 24000 ||
        !/^[\dMLHVCSQTAZmlhvcsqtaz.,+ \n\reE\t-]+$/.test(data)
      )
        throw Error();
      const path = document.createElementNS(
        "http://www.w3.org/2000/svg",
        "path",
      );
      path.setAttribute("d", data);
      const len = path.getTotalLength();
      if (!Number.isFinite(len) || len < 0.01) throw Error();
      finish(
        Array.from({ length: 112 }, (_, i) => {
          const p = path.getPointAtLength((len * i) / 112);
          return { x: p.x, y: p.y };
        }),
        "SVG",
      );
    } catch {
      toast("Choose an SVG containing a simple outline path.");
    }
  }
  return (
    <div className="gfx">
      <div className="line wrap">
        <button onClick={() => add("Text")}>
          <Type />
          Text
        </button>
        <button
          onClick={() => {
            D(!drawing);
            draw([]);
          }}
        >
          <Pencil />
          {drawing ? "Cancel" : "Pen"}
        </button>
        {drawing && (
          <button onClick={() => finish(pen, "Path")}>Close path</button>
        )}
        <small>{list.length}/24 layers</small>
      </div>
      <div className="shapeGrid">
        {Object.entries(preset).map(([name, v]) => (
          <button
            key={name}
            aria-label={"Add " + name}
            title={name}
            onClick={() => add(name)}
          >
            <svg viewBox="-5 -5 110 110">
              <polygon points={points(v)} fill="currentColor" />
            </svg>
          </button>
        ))}
      </div>
      <details>
        <summary>Import SVG outline</summary>
        <small>
          Uses the first path. Curves are sampled as editable points. Colors and
          transforms are set here.
        </small>
        <input
          aria-label="SVG outline"
          type="file"
          accept=".svg"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) importPath(f);
            e.target.value = "";
          }}
        />
      </details>
      <div className="artBoard">
        <svg
          ref={svg}
          viewBox="0 0 270 480"
          aria-label="Graphics canvas"
          onPointerDown={(e) => {
            if (drawing) {
              draw([...pen.slice(0, 119), location(e)]);
              return;
            }
            if (!g) return;
            move.current = { start: location(e), item: g };
            e.currentTarget.setPointerCapture(e.pointerId);
          }}
          onPointerMove={(e) => {
            const v = move.current;
            if (!v) return;
            const p = location(e);
            v.next = {
              x: unit(v.item.x + p.x - v.start.x),
              y: unit(v.item.y + p.y - v.start.y),
            };
            const selected = e.currentTarget.querySelector("[data-active]");
            if (selected)
              selected.setAttribute(
                "transform",
                "translate(" +
                  v.next.x * 2.7 +
                  "," +
                  v.next.y * 4.8 +
                  ") rotate(" +
                  g.angle +
                  ")",
              );
          }}
          onPointerCancel={() => (move.current = null)}
          onPointerUp={() => {
            if (move.current?.next) patch(move.current.next);
            move.current = null;
          }}
        >
          <rect height="480" width="270" fill="#14232a" />
          <rect y="141" width="270" height="198" fill="#314349" />
          <path
            stroke="#ffffff45"
            strokeDasharray="4 5"
            fill="none"
            d="M16 28H254V452H16Z M135 0V480 M0 240H270"
          />
          {list.map(
            (v, i) =>
              (i === selected || (at >= v.at && at < v.at + v.duration)) && (
                <g
                  key={i}
                  data-active={i === selected ? "yes" : undefined}
                  transform={
                    "translate(" +
                    v.x * 2.7 +
                    "," +
                    v.y * 4.8 +
                    ") rotate(" +
                    v.angle +
                    ")"
                  }
                  opacity={v.alpha / 100}
                >
                  {v.kind === "Text" ? (
                    <text
                      fill={v.fill}
                      stroke={v.stroke}
                      strokeWidth={v.outline / 2}
                      paintOrder="stroke"
                      fontFamily={v.font}
                      fontSize={Math.min(
                        25,
                        (v.width * 5) / Math.max(1, v.text.length),
                      )}
                      textAnchor="middle"
                      dominantBaseline="central"
                    >
                      {v.text}
                    </text>
                  ) : (
                    <polygon
                      points={points(v.points)}
                      transform={
                        "scale(" +
                        v.width * 0.027 +
                        "," +
                        (v.width * 0.027 * v.ratio) / 100 +
                        ") translate(-50,-50)"
                      }
                      fill={v.hollow ? "none" : v.fill}
                      stroke={v.stroke}
                      strokeWidth={v.outline * 0.5}
                      vectorEffect="non-scaling-stroke"
                      strokeLinejoin="round"
                    />
                  )}
                </g>
              ),
          )}
          {drawing && (
            <polyline
              points={pen.map((p) => p.x * 2.7 + "," + p.y * 4.8).join(" ")}
              stroke="#ffe360"
              strokeWidth={3}
              fill="none"
            />
          )}
          {drawing &&
            pen.map((p, i) => (
              <circle key={i} cx={p.x * 2.7} cy={p.y * 4.8} fill="#fff" r="4" />
            ))}
        </svg>
        <div>
          <small>
            {drawing
              ? "Tap to draw a closed shape."
              : "Select a layer, then drag to position. Guides show output bounds."}
          </small>
          {list.map((v, i) => (
            <button
              key={i}
              className={selected === i ? "primary" : ""}
              onClick={() => select(i)}
            >
              {i + 1} · {v.kind}
            </button>
          ))}
        </div>
      </div>
      {g && (
        <>
          <div className="line wrap">
            <strong>{g.kind}</strong>
            <span className="grow" />
            <button
              disabled={list.length >= 24}
              onClick={() => {
                update({
                  graphics: [
                    ...list,
                    { ...g, x: unit(g.x + 4), y: unit(g.y + 4) },
                  ],
                });
                select(list.length);
              }}
            >
              <Copy />
              Copy
            </button>
            <button
              aria-label="Delete graphic"
              onClick={() => {
                update({ graphics: list.filter((_, i) => i !== selected) });
                select(0);
              }}
            >
              <Trash2 />
            </button>
          </div>
          {g.kind === "Text" ? (
            <>
              <input
                aria-label="Layer text"
                value={g.text}
                maxLength={68}
                onChange={(e) => patch({ text: e.target.value })}
              />
              <Row name="Font">
                <Select
                  items={[
                    "Impact",
                    "Segoe UI",
                    "Verdana",
                    "Arial Black",
                    "Bahnschrift",
                  ]}
                  value={g.font}
                  set={(font) => patch({ font })}
                />
              </Row>
            </>
          ) : (
            <>
              <Row name="Outline only">
                <Toggle
                  label="Outline only"
                  on={g.hollow}
                  set={(hollow) => patch({ hollow })}
                />
              </Row>
              <details>
                <summary>Edit shape points</summary>
                <svg
                  viewBox="-5 -5 110 110"
                  style={{
                    width: "100%",
                    touchAction: "none",
                    background: "var(--edge)",
                  }}
                >
                  <polygon
                    points={points(g.points)}
                    fill={g.fill}
                    stroke={g.stroke}
                    strokeWidth="1"
                  />
                  {g.points.map((p: P, i: number) => (
                    <circle
                      key={i}
                      cx={p.x}
                      cy={p.y}
                      r={g.points.length > 30 ? 1.3 : 2.8}
                      fill="white"
                      stroke="black"
                      strokeWidth=".5"
                      style={{ cursor: "move" }}
                      onPointerDown={(e) =>
                        e.currentTarget.setPointerCapture(e.pointerId)
                      }
                      onPointerMove={(e) => {
                        const el = e.currentTarget;
                        if (!el.hasPointerCapture(e.pointerId)) return;
                        const a = new DOMPoint(
                          e.clientX,
                          e.clientY,
                        ).matrixTransform(el.getScreenCTM()!.inverse());
                        el.setAttribute("cx", String(unit(a.x)));
                        el.setAttribute("cy", String(unit(a.y)));
                      }}
                      onPointerUp={(e) => {
                        const el = e.currentTarget;
                        patch({
                          points: g.points.map((q: P, j: number) =>
                            i === j
                              ? {
                                  x: el.cx.baseVal.value,
                                  y: el.cy.baseVal.value,
                                }
                              : q,
                          ),
                        });
                      }}
                    />
                  ))}
                </svg>
              </details>
            </>
          )}
          <Row name="Fill / edge">
            {["fill", "stroke"].map((k) => (
              <input
                key={k}
                aria-label={k}
                type="color"
                value={g[k]}
                onChange={(e) => patch({ [k]: e.target.value })}
              />
            ))}
          </Row>
          <Row name="Animation">
            <Select
              items={[
                "Still",
                "Pop",
                "Slide up",
                "Slide left",
                "Zoom",
                "Tilt",
                "Spin",
                "Fade",
                "Pulse",
                "Float",
                "Bounce",
                "Flip",
                "Stamp",
                "Elastic",
                "Focus",
              ]}
              value={g.animation}
              set={(animation) => patch({ animation })}
            />
          </Row>
          {Object.entries({
            at: ["Start", c.start, c.end, 0.01],
            duration: ["Duration", 0.1, Math.min(90, c.end - c.start), 0.05],
            width: ["Size", 3, 100, 1],
            ratio: ["Height %", 10, 250, 1],
            x: ["X", 0, 100, 0.5],
            y: ["Y", 0, 100, 0.5],
            angle: ["Rotate", -180, 180, 1],
            alpha: ["Opacity", 0, 100, 1],
            outline: ["Outline", 0, 20, 1],
          }).map(([k, [label, min, max, step]]) =>
            g.kind === "Text" && k === "ratio" ? null : (
              <Field
                key={k}
                name={label}
                value={g[k]}
                min={min}
                max={max}
                step={step}
                set={(value: number) => patch({ [k]: value })}
              />
            ),
          )}
        </>
      )}
    </div>
  );
}
