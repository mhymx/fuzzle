import React from "react";
import { Check, ChevronDown } from "lucide-react";
export type Obj = Record<string, any>;
export const themes = [
  "Tatami",
  "Shoji",
  "Sumi",
  "Matcha",
  "Washi",
  "Kintsugi",
  "Midnight",
  "Graphite",
];
export const materials = ["Matte", "Frosted Glass", "Liquid Glass"];
export const profiles = [
  "Hybrid Auto",
  "Eco",
  "Balanced",
  "Turbo",
  "Ultra Quality",
  "Offline",
  "Custom",
];
export const fonts = ["Segoe UI", "Georgia", "Consolas", "Arial"];
export const gb = 1073741824;
export const size = (n = 0) =>
  n < 1048576
    ? (n / 1024).toFixed(0) + " KB"
    : n < gb
      ? (n / 1048576).toFixed(1) + " MB"
      : (n / gb).toFixed(1) + " GB";
export const time = (s = 0) =>
  [
    ...(s >= 3600 ? [Math.floor(s / 3600)] : []),
    Math.floor(s / 60) % 60,
    Math.floor(s % 60),
  ]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
export const native = () => (window as any).chrome?.webview;
export const key = () => sessionStorage.getItem("studio") || "";
export const media = (type: string, id: string) =>
  "/file/" + type + "/" + id + "?k=" + key();
export function toast(message: string) {
  window.dispatchEvent(new CustomEvent("note", { detail: message }));
}
export async function api(op: string, o?: Obj) {
  const r = await fetch("/api/" + op, {
    method: o ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Studio": key() },
    body: o ? JSON.stringify(o) : undefined,
  });
  const x = await r.json();
  if (!r.ok) {
    let msg = x.error || x.detail || "Action unavailable";
    toast(msg);
    throw Error(msg);
  }
  return x;
}
export function choose(op: string) {
  if (native()) native().postMessage(op);
  else toast("Use the installed desktop app for Windows file access.");
}
export function Select({
  items,
  value,
  set,
  label,
}: {
  items: string[];
  value: string;
  set: (v: string) => any;
  label?: string;
}) {
  return (
    <span className="select">
      <select
        aria-label={label || value}
        value={value}
        onChange={(e) => set(e.target.value)}
      >
        {items.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
      <ChevronDown size={13} />
    </span>
  );
}
export function Toggle({
  on,
  set,
  label,
}: {
  on: boolean;
  set: (v: boolean) => any;
  label: string;
}) {
  return (
    <button
      className="switch"
      aria-label={label}
      role="switch"
      aria-checked={!!on}
      onClick={() => set(!on)}
    >
      <i />
    </button>
  );
}
export function Row({ name, info, children }: any) {
  return (
    <div className="row">
      <div>
        <strong>{name}</strong>
        {info && <small>{info}</small>}
      </div>
      <div className="line">{children}</div>
    </div>
  );
}
export function Empty({ icon: Icon, title, desc, children }: any) {
  return (
    <section className="blank">
      <Icon size={24} />
      <h3>{title}</h3>
      <small>{desc}</small>
      {children}
    </section>
  );
}
export function Field({ name, value, set, min = 0, max = 100, step = 1 }: any) {
  return (
    <Row name={name}>
      <input
        type="range"
        aria-label={name}
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(e) => set(+e.target.value)}
      />
      <code>{value}</code>
    </Row>
  );
}
export function Swatch({ theme, chosen, set }: any) {
  return (
    <button
      className="swatch"
      data-theme={theme}
      aria-pressed={chosen}
      onClick={() => set(theme)}
    >
      <span className="mini">
        <i />
        <i />
        <i />
        <i />
        <i />
      </span>
      <span>
        {theme}
        {chosen && <Check size={13} />}
      </span>
    </button>
  );
}
