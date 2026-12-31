import React, { useState, useEffect, useRef } from "react";
import { Headphones, Music2, Plus, Trash2, FolderOpen } from "lucide-react";
import {
  api,
  media,
  Row,
  Field,
  Toggle,
  Obj,
  choose,
  toast,
  Select,
} from "./client";
import { parseSubtitleFile } from "./opencut/subtitles/parse";
export function ImportText({ c, edit }: any) {
  const [mode, M] = useState("Clip start");
  async function load(file: File) {
    try {
      if (file.size > 5 * 1024 * 1024)
        throw Error("Choose a subtitle file below 5 MB.");
      const result = parseSubtitleFile({
        fileName: file.name,
        input: await file.text(),
      });
      const words = result.captions
        .flatMap((x) => {
          const parts = x.text.trim().split(/\s+/),
            dt = x.duration / parts.length,
            start = x.startTime + (mode === "Clip start" ? c.start : 0);
          return parts
            .map((word, i) => ({
              word,
              start: Math.max(c.start, start + i * dt),
              end: Math.min(c.end, start + (i + 1) * dt),
              speaker: "Left",
              probability: 1,
            }))
            .filter((w) => w.end > w.start && w.word);
        })
        .sort((a, b) => a.start - b.start);
      if (!words.length)
        return toast("No captions in this interval. Check the time origin.");
      edit({ words });
      toast(
        words.length +
          " words imported · " +
          result.skippedCueCount +
          " cues skipped",
      );
    } catch (e: any) {
      toast(e.message);
    }
  }
  return (
    <details>
      <summary>Import captions · SRT / ASS</summary>
      <p>
        Replace this draft’s words. Cue timing is divided between words. Styling
        comes from Canvas.
      </p>
      <Row name="Time origin">
        <Select items={["Clip start", "Source start"]} value={mode} set={M} />
      </Row>
      <input
        type="file"
        accept=".srt,.ass"
        aria-label="Import subtitles"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) load(file);
          e.target.value = "";
        }}
      />
    </details>
  );
}
export function Library({ t, update, at }: any) {
  const [items, I] = useState<Obj[]>([]),
    [tab, S] = useState("Effects"),
    [id, A] = useState("fx01"),
    [tone, T] = useState("Original");
  const audio = useRef<HTMLAudioElement>(null);
  useEffect(() => {
    api("sounds", {})
      .then(I)
      .catch((e) => toast(e.message));
  }, []);
  const pick = items.find((v) => v.id === id),
    music = tab === "Music",
    bed = t.music;
  const pitch = music
    ? 1
    : tone === "Deep"
      ? 0.75
      : tone === "Bright"
        ? 1.32
        : 1;
  function tune() {
    if (audio.current) {
      audio.current.preservesPitch = false;
      audio.current.playbackRate = pitch;
    }
  }
  useEffect(tune, [pitch, id]);
  function add() {
    if (!pick) return;
    if (music) {
      update({ music: { asset: id, gain: -14, duck: true } });
      toast("Background music set");
      return;
    }
    if (t.cues.length >= 32) return toast("Remove a cue before adding more.");
    update({
      cues: [
        ...t.cues,
        {
          at,
          kind: pick.name,
          asset: id,
          duration: pick.duration / pitch,
          pitch,
          gain: -21,
          fade: 0.05,
          mute: false,
        },
      ],
    });
    toast(pick.name + " at " + at.toFixed(2) + " s");
  }
  return (
    <div className="audioShelf">
      <div className="between">
        <strong>Sound library</strong>
        <small>{items.length} sounds</small>
      </div>
      <div className="line">
        <button
          className={!music ? "primary" : ""}
          onClick={() => {
            S("Effects");
            A("fx01");
          }}
        >
          <Headphones />
          Effects
        </button>
        <button
          className={music ? "primary" : ""}
          onClick={() => {
            S("Music");
            A("bed01");
          }}
        >
          <Music2 />
          Music
        </button>
      </div>
      <div className="sampleList">
        {items
          .filter((i) => i.group === tab)
          .map((x) => (
            <button
              key={x.id}
              className={id === x.id ? "active" : ""}
              aria-pressed={id === x.id}
              onClick={() => A(x.id)}
            >
              {x.name}
              <small>{x.duration.toFixed(1)}s</small>
            </button>
          ))}
      </div>
      {!music && (
        <Row name="Pitch">
          <Select value={tone} items={["Original", "Deep", "Bright"]} set={T} />
        </Row>
      )}
      {pick && (
        <audio
          ref={audio}
          onLoadedMetadata={tune}
          controls
          preload="metadata"
          src={media("sound", id)}
        />
      )}
      <div className="line wrap">
        <button className="primary" onClick={add} disabled={!pick}>
          <Plus />
          {music ? "Use music" : "Add at playhead"}
        </button>
        <button onClick={() => choose(music ? "music" : "sound")}>
          <FolderOpen />
          MP3 / MP4
        </button>
      </div>
      <small>
        {music
          ? "Local audio loops under the cut. Video imports use their audio track."
          : "Cues follow source time. Move the playhead inside a kept cut."}
      </small>
      {bed && (
        <>
          <Row
            name="Music"
            info={
              bed.path?.split("\\").pop() ||
              items.find((v) => v.id === bed.asset)?.name
            }
          >
            <button
              aria-label="Remove music"
              onClick={() => update({ music: null })}
            >
              <Trash2 />
            </button>
          </Row>
          <Field
            name="Music · dB"
            min={-60}
            max={6}
            step={1}
            value={bed.gain}
            set={(gain: number) => update({ music: { ...bed, gain } })}
          />
          <Row name="Lower under dialogue">
            <Toggle
              label="Duck music"
              on={bed.duck}
              set={(duck: boolean) => update({ music: { ...bed, duck } })}
            />
          </Row>
        </>
      )}
    </div>
  );
}
