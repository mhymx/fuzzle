import React, { useState } from "react";
import { Obj, Select, Toggle } from "./client";

export const defaults = {
  durationMode: "Custom", framing: "As edited", captionLook: "As edited",
  pauseCut: false, pauseMs: 1200, fillerCut: false, phrases: "", spread: false,
};
const looks: Record<string,string> = {
  Default: "#ffdd47", Hormozi: "#47ff63", MrBeast: "#ff4848",
  Minimal: "#fff", TikTok: "#ff34a7", Neon: "#ff41ff", Podcast: "#99e0ff",
};
export function Generation({ options: o, set, highlights, reset }: any) {
  const [tab, go] = useState("Captions");
  const patch = (x: Obj) => set({ ...o, ...x });
  return (
    <details className="generation">
      <summary>Clip settings &nbsp; · &nbsp; {highlights && o.durationMode+" · "}{o.captionLook} captions · {o.framing}</summary>
      <div className="genTools">
        <div className="genTabs">
          {["Captions","Framing","Cleanup"].map(k =>
            <button key={k} aria-pressed={tab===k} onClick={()=>go(k)}>{k}</button>)}
          <button onClick={reset}>Reset</button>
        </div>
        {tab==="Captions" && <div className="genLooks">
          <div className="genChoices">
            {["As edited", ...Object.keys(looks), "Off"].map(k =>
              <button key={k} aria-pressed={o.captionLook===k} onClick={()=>patch({captionLook:k})}>
                <i style={{background:looks[k] || "var(--muted)"}}/>{k}
              </button>)}
          </div>
          <div className="captionDemo" style={{fontFamily:["Minimal","Podcast"].includes(o.captionLook)?"Segoe UI":"Impact",color:o.captionLook==="MrBeast"?"#fff636":o.captionLook==="Neon"?"#58ffff":"white"}}>
            <span>THE MOMENT<br/>IT CLICKED</span>
            {o.captionLook!=="Off" && <strong key={o.captionLook}>RIGHT <b style={{color:looks[o.captionLook] || "white"}}>HERE</b></strong>}
          </div>
        </div>}
        {tab==="Framing" && <div className="genChoices">
          {Object.entries({"As edited":"Use edit style","Auto 9:16":"Faces or full frame","Full frame 9:16":"Fit over blur","Speaker pan":"Follow detected faces","Split-screen":"Stack left and right","Original":"Source aspect ratio"}).map(([k,v])=>
            <button key={k} aria-pressed={o.framing===k} onClick={()=>patch({framing:k})}>{k}<small>{v}</small></button>)}
        </div>}
        {tab==="Cleanup" && <div className="genCuts">
          <div className="between">Shorten long pauses<Toggle label="Shorten long pauses" on={o.pauseCut} set={pauseCut=>patch({pauseCut})}/></div>
          {o.pauseCut && <label><input type="number" min={250} max={3000} step={50} value={o.pauseMs} onChange={e=>patch({pauseMs:+e.target.value})} onBlur={()=>patch({pauseMs:Math.min(3000,Math.max(250,o.pauseMs))})}/> ms</label>}
          <div className="between">Remove fillers<Toggle label="Remove fillers" on={o.fillerCut} set={fillerCut=>patch({fillerCut})}/></div>
          {o.fillerCut && <input maxLength={300} aria-label="Extra phrases" placeholder="Extra phrases, separated by commas" value={o.phrases} onChange={e=>patch({phrases:e.target.value})}/>}
          <small>Review cuts in the editor. Custom cleanup replaces automatic tightening.</small>
        </div>}
      </div>
    </details>
  );
}
export function Duration({o,set}:any) {
  return <Select label="Clip length" items={["Custom","Auto","Short · 15–30s","Medium · 30–60s","Long · 1–2 min"]} value={({Short:"Short · 15–30s",Medium:"Medium · 30–60s",Long:"Long · 1–2 min"} as Obj)[o.durationMode] || o.durationMode} set={s=>set({...o,durationMode:s.split(" ")[0]})}/>;
}
export function Progress({job:j}:any) {
  const eta=j.startedAt && j.percent>=10 ? Math.ceil(Math.max(0,Date.now()/1000-j.startedAt)*(100-j.percent)/j.percent/60):0;
  return <>
    <progress value={j.percent} max={100}/>
    {j.kind==="Auto Edit" && <small>{j.percent<35?"Reading video":j.percent<75?"Transcribing":j.percent<76?"Finding moments":j.percent<94?"Editing":"Rendering preview"} · {j.percent}% {eta>0 && eta<240?" · ~"+eta+" min left":""}</small>}
  </>;
}
