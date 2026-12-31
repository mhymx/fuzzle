import { useState, useRef, useEffect } from "react";
import { Obj } from "./client";

export function Framing({ t, update, at }: any) {
  const [mode, change] = useState("cam");
  const canvas = useRef<HTMLCanvasElement>(null),
    drag = useRef<Obj | null>(null);
  const [rect, set] = useState<Obj | null>(null);
  const pos = (e: any) => {
    const r = e.currentTarget.getBoundingClientRect();
    return [
      Math.min(100, Math.max(0, (100 * (e.clientX - r.left)) / r.width)),
      Math.min(100, Math.max(0, (100 * (e.clientY - r.top)) / r.height)),
    ];
  };
  useEffect(() => {
    const v = document.querySelector(
      ".editing .screen video",
    ) as HTMLVideoElement;
    const output = canvas.current;
    if (!v || !output) return;
    const draw = () => {
      if (!v.videoWidth || v.readyState < 2) return;
      const g = output.getContext("2d");
      if (!g) return;
      output.width = 640;
      output.height = Math.round((640 * v.videoHeight) / v.videoWidth);
      const w = output.width,
        h = output.height;
      g.drawImage(v, 0, 0, w, h);
      for (const key of ["cam", "game"]) {
        const active = key === mode;
        const x = (((active ? rect?.X : null) ?? t[key + "X"]) * w) / 100;
        const y = (((active ? rect?.Y : null) ?? t[key + "Y"]) * h) / 100;
        const width = (((active ? rect?.W : null) ?? t[key + "W"]) * w) / 100;
        const height = (((active ? rect?.H : null) ?? t[key + "H"]) * h) / 100;
        const accent = key === "cam" ? "#84f6cb" : "#ffd078";
        g.strokeStyle = accent;
        g.lineWidth = active ? 4 : 2;
        g.strokeRect(x + 1, y + 1, width - 2, height - 2);
        g.fillStyle = accent;
        g.fillRect(x, y, 100, 28);
        g.fillStyle = "#18241d";
        g.font = "bold 19px Segoe UI";
        g.fillText(key === "cam" ? "Camera" : "Screen", x + 10, y + 21);
      }
    };
    draw();
    v.addEventListener("seeked", draw);
    v.addEventListener("loadeddata", draw);
    return () => {
      v.removeEventListener("seeked", draw);
      v.removeEventListener("loadeddata", draw);
    };
  }, [mode, t, at, rect]);
  return (
    <div className="framing">
      <div className="line">
        <strong>Draw a crop</strong>
        <span className="grow" />
        {["cam", "game"].map((k) => (
          <button
            key={k}
            className={k === mode ? "primary" : ""}
            onClick={() => change(k)}
          >
            {k === "cam" ? "Camera" : "Screen"}
          </button>
        ))}
      </div>
      <canvas
        aria-label="Select source crop"
        ref={canvas}
        onPointerDown={(e) => {
          const [x, y] = pos(e);
          drag.current = { x, y };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (!drag.current) return;
          const [x, y] = pos(e),
            a = drag.current;
          set({
            X: Math.min(x, a.x),
            Y: Math.min(y, a.y),
            W: Math.abs(x - a.x),
            H: Math.abs(y - a.y),
          });
        }}
        onPointerCancel={() => {
          drag.current = null;
          set(null);
        }}
        onPointerUp={(e) => {
          const a = drag.current;
          drag.current = null;
          set(null);
          if (!a) return;
          const [x, y] = pos(e);
          const round = (n: number) => Math.round(n * 10) / 10;
          if (Math.abs(x - a.x) >= 10 && Math.abs(y - a.y) >= 10)
            update({
              [mode + "X"]: round(Math.min(x, a.x)),
              [mode + "Y"]: round(Math.min(y, a.y)),
              [mode + "W"]: round(Math.abs(x - a.x)),
              [mode + "H"]: round(Math.abs(y - a.y)),
              cropSource: "Manual crop",
            });
        }}
      />
      <small>
        Drag across the image to select at least 10% on each axis.{" "}
        {t.cropSource || ""}
      </small>
    </div>
  );
}
