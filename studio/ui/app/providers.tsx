import { useEffect, useState } from "react";
import { Row, api, Select, size, choose, toast, Toggle } from "./client";
import {
  RefreshCw,
  ArrowUpRight,
  Cloud,
  HardDrive,
  Cpu,
  FolderOpen,
} from "lucide-react";
export function Providers({ data, queue, save, p }: any) {
  const s = data.prefs,
    hw = data.pc,
    offline = s.profile === "Offline";
  const [pane, tab] = useState("Routing"),
    [items, set] = useState<any[]>([]),
    [models, weights] = useState<any[]>([]),
    [choice, pick] = useState<any>({}),
    [log, show] = useState(""),
    [loading, busy] = useState(false);
  const [url, U] = useState(s.endpoint || ""),
    [model, M] = useState(s.endpointModel || "");
  const k = data.remote[0],
    custom = data.remote[1];
  const [choiceId, chooseId] = useState("");
  const live = k.offers || [];
  const chosen =
    live.find(
      (x: any) => x.id === (choiceId || (s.engine === k.name ? s.model : "")),
    ) || live[0];
  const tested = k.byModel?.[chosen?.id] || {};
  const kiloStatus =
    !k.authenticated ||
    ["Processing", "Rate-limited", "Interrupted"].includes(k.status)
      ? k.status
      : tested.error
        ? "Check model"
        : tested.last
          ? "Ready"
          : "Authenticated";
  const label = (x: any) =>
    x.label +
    " · " +
    (x.paid ? "Paid" : "Free") +
    " · " +
    (x.vision ? "Images + text" : "Text");
  const scan = () => {
    busy(true);
    Promise.all([api("models", {}), api("catalog", {})])
      .then(([i, m]) => {
        set(i);
        weights(m);
      })
      .finally(() => busy(false));
  };
  const recent = data.jobs.find((j: any) =>
    [
      "Install model",
      "Start runtime",
      "Benchmark",
      "Check Kilo",
      "Set up provider",
    ].includes(j.kind),
  );
  useEffect(() => {
    scan();
  }, [recent?.state, offline]);
  const running = recent && ["queued", "working"].includes(recent.state);
  const use = (engine: string, model: string) => save({ engine, model });
  const useSignal = () => use("Signals", "");
  const installed = models.filter((x: any) => x.installed);
  const rec = installed.find(
    (x: any) => x.name.startsWith("Qwen3 0.6") && x.memory < hw.available,
  );
  const recommend = async () => {
    if (rec) {
      await use(
        hw.free > 1200 &&
          items.some((x) => x.name === "llama.cpp Vulkan" && x.available)
          ? "llama.cpp Vulkan"
          : "Bundled llama.cpp",
        rec.name,
      );
    } else {
      await useSignal();
    }
    toast("Local editing configured");
  };
  return (
    <>
      <div className="heading">
        <div>
          <h1>AI providers</h1>
          <small>
            {hw.gpu || "Windows CPU"} · {hw.available} GiB RAM free ·{" "}
            {hw.free || 0} MiB VRAM free
          </small>
        </div>
        <button onClick={scan} disabled={loading}>
          <RefreshCw />
          {loading ? "Checking…" : "Rescan"}
        </button>
      </div>
      <div className="line wrap">
        <div className="segment">
          {["Routing", "Models", "Runtimes", "Results"].map((x) => (
            <button
              key={x}
              className={pane === x ? "active" : ""}
              onClick={() => tab(x)}
            >
              {x}
            </button>
          ))}
        </div>
        <span className="grow" />
        <small>
          Using{" "}
          {offline && ["Custom endpoint", "Kilo.ai"].includes(s.engine)
            ? "Signals · offline"
            : s.engine || "Signals"}{" "}
          {s.model && !offline ? " · " + s.model : ""}
        </small>
      </div>
      {running && (
        <small role="status">
          {recent.message} · {recent.percent}%
        </small>
      )}
      {pane === "Routing" && (
        <>
          <section className="provider">
            <Row
              name="Kilo.ai"
              info={
                (k.location || "CLI") +
                " " +
                (k.version || "") +
                " · " +
                (offline ? "Offline" : kiloStatus)
              }
            >
              <button
                disabled={offline || running || !k.installed}
                onClick={() => queue("Check Kilo", {})}
              >
                {k.authenticated ? "Refresh models" : "Check sign-in"}
              </button>
            </Row>
            {chosen ? (
              <>
                <div className="line wrap routeSelect">
                  <select
                    aria-label="Kilo model"
                    value={chosen.id}
                    onChange={(e) => chooseId(e.target.value)}
                  >
                    {live.map((x: any) => (
                      <option key={x.id} value={x.id}>
                        {label(x)}
                      </option>
                    ))}
                  </select>
                  <button
                    className="primary"
                    disabled={
                      offline ||
                      running ||
                      !k.authenticated ||
                      k.status === "Rate-limited"
                    }
                    onClick={() => use(k.name, chosen.id)}
                  >
                    {s.engine === k.name && s.model === chosen.id
                      ? "Selected"
                      : "Use Kilo"}
                  </button>
                </div>
                <small>
                  {chosen.paid
                    ? "Paid · $" +
                      chosen.input +
                      " input / $" +
                      chosen.output +
                      " output per million tokens. Confirmation required per edit."
                    : "Free tier · shared quota. No automatic switch to a paid model."}
                </small>
              </>
            ) : (
              <small>
                Sign in through Kilo Desktop or use the included CLI. Check
                access to list live models.
              </small>
            )}
            <small>
              Each approved edit sends timestamped dialogue
              {chosen?.vision
                ? " and optionally one contact sheet with up to nine frames"
                : ""}
              . Kilo can retain sessions. Free providers may collect data.
            </small>
            <small>
              Free NVIDIA endpoints are for trial use. Exclude private or
              sensitive data. Use Editor → Kilo Desktop review for a manual
              message.
            </small>
            <div className="line wrap">
              <button disabled={offline} onClick={() => choose("kilo-desktop")}>
                Open Kilo Desktop
              </button>
              {live.some(
                (x: any) => x.id === "particle-ai/particle-1:free" && !x.paid,
              ) && (
                <button
                  disabled={offline || running || !k.authenticated}
                  onClick={() => {
                    const id = "particle-ai/particle-1:free";
                    chooseId(id);
                    use(k.name, id);
                  }}
                >
                  Use Particle backup
                </button>
              )}
            </div>
            {(tested.error || (!k.authenticated && k.error)) && (
              <small role="status">{tested.error || k.error}</small>
            )}
            {k.authenticated && chosen && (
              <small>
                Text · {tested.textState || "Untested"}　Images ·{" "}
                {chosen.vision
                  ? tested.visionState || "Untested"
                  : "Unsupported"}
                {tested.last ? "　Last result · " + tested.last + " s" : ""}
              </small>
            )}
            <small>
              <button
                onClick={() => choose("kilo-login")}
                disabled={offline || !k.installed || running}
              >
                Sign in with Kilo
              </button>{" "}
              <a target="_blank" href="https://kilo.ai/terms">
                Terms
              </a>{" "}
              ·{" "}
              <a
                target="_blank"
                href="https://kilo.ai/docs/gateway/usage-and-billing"
              >
                Limits
              </a>
            </small>
          </section>
          <section className="provider">
            <Row
              name="Local Qwen"
              info={
                rec
                  ? "Runs on this PC · 610 MiB installed"
                  : !models.length
                    ? "Checking local weights…"
                    : installed.some((x) => x.name.startsWith("Qwen3 0.6"))
                      ? "Installed · Close other apps to free memory"
                      : "Qwen3 0.6B · optional 610 MiB download"
              }
            >
              <button
                onClick={() => {
                  const name = models.find((x: any) =>
                    x.name.startsWith("Qwen3 0.6"),
                  );
                  if (name?.installed) use("Bundled llama.cpp", name.name);
                  else if (
                    name &&
                    confirm("Install Qwen3 on the primary drive and select it?")
                  )
                    queue("Set up provider", { name: name.name });
                }}
                disabled={running || !models.length || (offline && !rec)}
              >
                {!models.length
                  ? "Checking…"
                  : s.model?.startsWith("Qwen3 0.6")
                    ? "Selected"
                    : installed.some((x) => x.name.startsWith("Qwen3 0.6"))
                      ? "Use Qwen"
                      : "Install Qwen"}
              </button>
            </Row>
            <Row
              name="Local processing"
              info="Keep speech, scene detection and moment selection on this PC. No model download required."
            >
              <button onClick={useSignal}>
                {s.engine === "Signals" ? "Selected" : "Use signals"}
              </button>
            </Row>
            <Row
              name={rec ? "Qwen3 · fits now" : "Speech + scene detection"}
              info="Use available local components. Additional engines are optional."
            >
              <button onClick={recommend}>Set up recommended</button>
            </Row>
            <Row name="Processing profile">
              <Select
                items={[
                  "Hybrid Auto",
                  "Eco",
                  "Balanced",
                  "Quality",
                  "Ultra Quality",
                  "Offline",
                ]}
                value={s.profile || "Hybrid Auto"}
                set={(profile) => save({ profile })}
              />
            </Row>
          </section>
          <details>
            <summary>
              Custom OpenAI-compatible endpoint · {custom.status}
            </summary>
            <section>
              <input
                placeholder="https://host/v1 or http://127.0.0.1:8080/v1"
                value={url}
                onChange={(e) => U(e.target.value)}
              />
              <input
                placeholder="Model ID"
                value={model}
                onChange={(e) => M(e.target.value)}
              />
              <small>
                Set FUZZLE_ENDPOINT_URL and FUZZLE_ENDPOINT_KEY outside Fuzzle
                for a private service. Enter a base URL without secrets.
                Provider fees may apply.
              </small>
              <button
                disabled={offline || !model || !url}
                onClick={() => {
                  try {
                    const u = new URL(url);
                    if (
                      u.username ||
                      u.password ||
                      u.search ||
                      u.hash ||
                      !(
                        u.protocol === "https:" ||
                        (u.protocol === "http:" &&
                          ["localhost", "127.0.0.1", "[::1]"].includes(
                            u.hostname,
                          ))
                      )
                    )
                      throw Error();
                    save({
                      engine: "Custom endpoint",
                      endpoint: url,
                      endpointModel: model,
                      model,
                    });
                  } catch {
                    toast("Use HTTPS or a local endpoint without credentials.");
                  }
                }}
              >
                Use endpoint
              </button>
            </section>
          </details>
        </>
      )}
      {pane === "Models" && (
        <>
          <section>
            <Row
              name="Whisper Small + MiniLM"
              info="Included · multilingual transcription and local semantic matching"
            >
              <button onClick={() => api("open", { folder: "Models" })}>
                <FolderOpen />
                Folder
              </button>
            </Row>
          </section>
          <h4>Optional weights · primary drive</h4>
          <section className="provider">
            {models.map((x) => (
              <Row
                key={x.name}
                name={x.name}
                info={
                  size(x.bytes) +
                  " download · about " +
                  x.memory +
                  " GiB free RAM · " +
                  (x.memory > hw.available
                    ? "Insufficient headroom now"
                    : "Fits estimate")
                }
              >
                {x.installed ? (
                  <>
                    <small>Installed</small>
                    <button onClick={() => tab("Runtimes")}>
                      Choose engine
                    </button>
                    <button
                      onClick={async () => {
                        if (
                          confirm(
                            "Remove only the verified " +
                              x.name +
                              " weights from Fuzzle?",
                          )
                        ) {
                          await api("remove", { name: x.name });
                          scan();
                        }
                      }}
                    >
                      Remove
                    </button>
                  </>
                ) : (
                  <button
                    disabled={offline || running || x.memory > hw.ram}
                    onClick={() =>
                      confirm(
                        "Download " +
                          x.name +
                          " (" +
                          size(x.bytes) +
                          ") to the primary drive?",
                      ) && queue("Install model", { name: x.name })
                    }
                  >
                    Install
                  </button>
                )}
              </Row>
            ))}
          </section>
        </>
      )}
      {pane === "Runtimes" && (
        <>
          <div className="between">
            <small>
              Managed servers start on demand. Stop affects only Fuzzle
              processes.
            </small>
            <button
              onClick={async () =>
                show(log ? "" : await api("runtime-log", {}))
              }
            >
              {log ? "Hide" : "View"} log
            </button>
          </div>
          {log && <pre className="log">{log}</pre>}
          {["Managed", "Existing endpoints"].map((group, i) => (
            <div key={group}>
              <h4>{group}</h4>
              <section className="provider">
                {items
                  .filter((r) => (i ? !r.managed : r.managed))
                  .map((r) => {
                    const name = r.name,
                      list = r.models.map((m: any) => m.name),
                      v =
                        choice[name] ||
                        (s.engine === name && list.includes(s.model)
                          ? s.model
                          : r.model || list[0]);
                    const status =
                      r.state ||
                      (r.error ? "Unavailable" : v ? "Ready" : "No weights");
                    const test = () =>
                      queue("Benchmark", {
                        engine: name,
                        model: v,
                        project: p?.id,
                      });
                    return (
                      <div className="runtime" key={name}>
                        <Row
                          name={name + (r.port ? " · " + r.port : "")}
                          info={
                            (r.port === 10100 ? "/inference/v1 · " : "") +
                            (r.version || "") +
                            " · " +
                            status
                          }
                        >
                          {v && (
                            <Select
                              label={name + " model"}
                              value={v}
                              items={list}
                              set={(value) =>
                                pick({ ...choice, [name]: value })
                              }
                            />
                          )}
                        </Row>
                        {r.error && <small>{r.error}</small>}
                        <div className="line wrap">
                          {r.managed && !r.available ? (
                            <small>
                              Install the optional runtime, then rescan.
                            </small>
                          ) : v ? (
                            <>
                              <button onClick={() => use(name, v)}>
                                {s.engine === name && s.model === v
                                  ? "Selected"
                                  : "Use"}
                              </button>
                              {r.managed &&
                                (r.owned ? (
                                  <button
                                    disabled={running}
                                    onClick={async () => {
                                      await api("runtime-stop", {});
                                      scan();
                                    }}
                                  >
                                    Stop
                                  </button>
                                ) : (
                                  <button
                                    disabled={running}
                                    onClick={() =>
                                      queue("Start runtime", {
                                        engine: name,
                                        model: v,
                                      })
                                    }
                                  >
                                    {r.error ? "Retry" : "Start"}
                                  </button>
                                ))}
                              <button disabled={running} onClick={test}>
                                Test
                              </button>
                            </>
                          ) : r.managed ? (
                            <button onClick={() => tab("Models")}>
                              Choose model
                            </button>
                          ) : null}
                        </div>
                      </div>
                    );
                  })}
              </section>
            </div>
          ))}
          <small>
            Flash-MoE requires Apple Metal. Granite MoE is a separate sparse
            model supported by the Windows llama.cpp runtime.
          </small>
        </>
      )}
      {pane === "Results" && (
        <>
          <section>
            <Row
              name="Latest run"
              info={recent?.message || "Run Test in Runtimes or use Auto Edit."}
            />
            {data.remote.map((r: any) => (
              <Row key={r.name} name={r.name} info={r.error || r.status}>
                <small>
                  {r.last ? r.last + " s · " + r.frames + " frames" : ""}
                </small>
              </Row>
            ))}
          </section>
          {data.bench.map((b: any) => (
            <section key={b.engine + b.model}>
              <h3>
                {b.engine} · {b.model}
              </h3>
              {b.rows.map((r: any) => (
                <Row
                  key={r.language}
                  name={r.language + " · " + r.hook}
                  info={
                    r.start +
                    "–" +
                    r.end +
                    " s · " +
                    r.elapsed +
                    " s elapsed · " +
                    (r.tps || "—") +
                    " tokens/s"
                  }
                />
              ))}
            </section>
          ))}
        </>
      )}
    </>
  );
}
