# Fuzzle timeline and OpenCut coverage

Fuzzle uses OpenCut Classic as its main source of shared editing algorithms. The Windows app supplies its own panels, project format, frame planner and FFmpeg renderer. Changes run inside the installed app. No OpenCut account, hosted editor or additional installation is needed.

The upstream revisions inspected for this build were [Classic cf5e79e](https://github.com/OpenCut-app/opencut-classic/tree/cf5e79e919144200294fb9fed22a222592a0aeea) and [editor e668010](https://github.com/OpenCut-app/editor/tree/e668010778568641babef2cc40be4703ae6916d6). The newer desktop revision contains a Rust application with browser, inspector, preview and timeline panels. Its panel scaffold is separate from the mature Classic editing implementation. See the [MIT notice](ui/app/opencut/LICENSE) and [module inventory](docs/upstream.csv). The inventory maps source areas to local features. It does not certify every upstream action.

## Workflow

1. Add video and choose **Edit full video** for direct access without transcription. For speech-led editing, run Auto Edit and choose Reaction or Interview. For a standard clip, **Improve** creates a vertical sequence. This step uses local signals and any analysis already attached to the clip. Save a variation first if you want to retain the original as a separate clip.
2. Switch clips from the menu above the monitor. **Auto clip** opens discovery for the original recording. **Improve** styles the current selection, adds sound and respects the source cuts. Undo reverses the pass. Review the result before saving.
3. The monitor shows source time. Click the waveform, a transcript line or a track to move. In **Cuts**, split, trim, reorder, ripple delete and adjust speed. Select the incoming section to change its transition and duration. Cut and Fade also work on the first section.
4. Use **Canvas** to draw the camera and gameplay regions, set a round, square or rectangular camera, or switch it off. Adjust headline size, position, font, accent, word animation and blur. Use **Text** to fix words or import timed SRT or ASS. Imported cues retain their timing with an equal division among words. Select clip-relative or original source time first. Embedded ASS styling is replaced by Canvas styling.
5. In **Layers**, add a local video, PNG, JPEG or WebP at the playhead. Set time, duration, width and position. In **FX**, combine a look with timed tags, flashes, punches, glow, color separation and motion blur. Use short bursts of bright effects carefully.
6. In **Cues**, audition the library. Select pitch, add the effect at the playhead and adjust time, gain and fades. Pick **Music** for a loop or import local MP3, WAV, M4A, AAC, FLAC, OGG or audio from compatible video files. A video needs an audio stream. Lower under dialogue automatically reduces the music level while someone talks. Use **Audio** for recordings and speech. Keep linked media accessible.
7. **Preview** renders the mix and effects. Save a version, close the project and reopen it before a critical export. Use **Exports → Recreate edit** to reopen saved settings with the same source. An MP4 alone cannot restore edit decisions.

## Using the workspace

- On the left, Media accepts files dragged from Windows Explorer. Drop one file at a time in the target for a layer, sound cue or background music. Audio imports from video require an audio stream. The music fader appears in Music. The Cues inspector offers audition, pitch and ducking.
- Drag a block horizontally to change its source timing. Drag either end to trim. Use the ruler to seek and Split to cut the selected block. Video rows play in the sequence order shown under Cuts. Dragging a video block changes its source range. Use Move earlier or Move later to reorder. A media layer with Fill frame and Replace audio can substitute footage for an interval. A separate independent multivideo ripple timeline is not supported.
- Text and Shapes open Art. Choose a style, move on the layout guide, change points or draw a polygon. SVG import samples only the first outline. Style and transform information is rebuilt locally. The guide is schematic. Preview shows the final composition. Time-limited animations have fixed presets.
- Choose a transition on the incoming video segment. Adjust controls rotation, stabilization, noise reduction, color and output. Studio composition uses the reaction camera or stacked interview in 9:16. Fill uses the whole frame. A 2160p setting scales the frame and increases CPU, VRAM and storage use. The reference export tests cover 720p and 1080p.
- The compact startup screen checks key installed files against the local manifest and opens the library. It does not download updates. Use the Releases page for new builds.

## Implementation and evidence

| Capability | Entry point and dependency | Validation and limits |
| --- | --- | --- |
| Browser, projects, media bin and inspector | Library, Editor and Layers, SQLite and native picker | Windows import, Unicode paths, proxy, saved variations and reopening tested. Projects are Fuzzle documents. |
| Cut, split, retime, snapping, ripple, timeline pixels | Sequence, Classic modules under ui/app/opencut | Used in the timeline. Frame counts verified on rendered sequences. Source lanes show original positions. Output follows row order. |
| Ramps, freeze, reverse, markers and transitions | Cuts, Bézier helpers and api/timeline.py | Engine test covers all 23 incoming effects. Transitions composite from the outgoing last frame to avoid losing dialogue. No adjustable overlap handles. Ramps are piecewise. Reverse segments are capped at eight seconds. |
| Waveform, audio and volume | Classic audio utilities, Cues and FFmpeg | Local amplitude display, music audition and timed cues tested. One ducked music bus, one narration and up to 32 cues. No arbitrary track mixer or stem separation. |
| Captions, text and graphics | Classic ASS and SRT readers, Text, Canvas, libass | SRT import and undo tested. ASS parser included. Only timings and text transfer. Kinetic captions and timed tags render separately. |
| Color, overlay and motion | FX and Layers, FFmpeg and libass | Ten overlays, mixed audio, MP4, image, blur and chromatic effects exercised by tests/test_compose.py. Up to six media overlays and 16 timed effects. The Art tab supports 28 shapes, polygon drawing, SVG first-path sampling, editable points and timed text. No general blend graphs. |
| Animation, canvas and masks | Canvas and Layers, Classic Bézier evaluation | Position keys, smooth or linear easing and camera presets. No general-purpose property graph editor, tracking masks or full sticker catalog. |
| History, commands and shortcuts | Editor, Versions and local drafts | Draft recovery and undo tested. Undo stacks are per session. Saved revisions persist. Shortcut coverage is partial. No general clipboard of upstream track elements. |
| Preview, export and offline processing | Preview, Exports, local FFmpeg, Whisper and optional proxies | Original-source final render and decode. The monitor is a source monitor. Effects require a rendered preview. WebGL, WebCodecs and Classic WASM rendering paths are replaced. |
| Hosted features | Provider manager and offline mode | Hosted accounts, collaboration, third-party sound search and remote stock libraries are excluded. Optional model submissions require consent. |

No native Classic project import or export, upstream keyboard parity, unrestricted layer graph or parity with every upstream panel is claimed. The app retains the inherited SupoClip attribution and license. The bundled sound library consists of six original loop edits and twenty original sound effects generated for Fuzzle using Sound. Three additional procedural cues render locally.

## Repeatable checks

From the parent of the source directory after staging, run the following commands in PowerShell.

    & kit/runtime/python.exe -B source/studio/tests/test_local.py
    & kit/runtime/python.exe -B source/studio/tests/test_compose.py

The second command generates temporary color and tone fixtures, renders each transition and compares video frame counts with audio duration. No provider, credentials or user footage are required.
