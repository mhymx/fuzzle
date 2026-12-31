# Fuzzle for Windows

Fuzzle 2.1 adds a Windows editor and local highlight selection to SupoClip.

Based on SupoClip. [Original repository](https://github.com/FujiwaraChoki/supoclip) · [Official website](https://www.supoclip.com/)

[User guide](GUIDE.md) · [Editor](EDITOR.md) · [Test results](BENCHMARKS.md) · [Project layout](#project-layout)

## Install and edit

Run **Fuzzle-2.1.0-x64.exe**. Choose Local editing to enable multilingual local speech, semantic search, automatic selection, rendering and downloading. Use the Windows WebView2 runtime and .NET Framework 4.8 included on the tested Windows 11 system. The application runs as the current user. Allow at least 3 GB for setup plus space for exports. A fresh setup uses no model download. Optional GGUF files need internet access and additional storage. Review Windows security prompts before installing.

1. Choose the primary folder. A separate installation preserves the existing SupoClip stack, its logins and projects. Settings opens the original workstation when available. FuzzleClips uses a separate catalogue and a Windows session instead of an additional password. There is no automatic import of the old database.
2. Use **Choose video from PC** or drop recordings. The default links in place. Select **Copy to library** before choosing removable footage to retain a managed copy. For online sources, preview the link, choose a resolution and download only authorized material. Availability depends on the site.
3. Open Moments and choose **Auto Edit**. Recordings through 90 seconds default to whole-clip polish. Longer recordings default to highlights. Change the mode to override this. Fresh only excludes previously selected times and lexically similar passages. Results are estimates. Review context and caption timing, particularly code-switching and speech over noise.
4. For Reaction or Interview, open **Editor → Sequence**. Use Cuts, Canvas, Layers, FX and Cues. A speed ramp changes the output length. Preview uses the same render plan as export. For standard highlights, open **Edit**. Set in and out points, edit caption words and timing under Text, choose an aspect ratio, add local voice or cutaways and save. Preview renders the output from the original. The source monitor and safe-area guide are aids, not a final composite. Split creates a second variation. Join span includes all intervening footage.
5. **Export** writes a new video and JSON sidecar in the dated batch folder. H.264 / AAC is the playback default. Use an external player for formats outside WebView2 support. Offline mode blocks online acquisition, external editorial calls and Gemini speech.

## Editor

See the [timeline and effect guide](EDITOR.md) for clip switching, automatic styling, SRT and ASS import, music and external media, transitions and limits. Use **Models → Routing** for Kilo, Particle, local runtimes or an optional compatible endpoint. Choose **Use Particle backup** to switch explicitly. This selection changes where approved future requests go. A failed vision request is never proof of successful image analysis.

## Installation choices

For a new installation or an update, use the [Windows installer](https://github.com/mhymx/fuzzle/releases/download/v2.1.0/Fuzzle-2.1.0-x64.exe). Back up your library first. Close Fuzzle, select the existing folder and keep your settings when upgrading.

## Kilo and data handling

Use **Models → Routing → Check sign-in** or **Refresh models**. The app resolves the installed Kilo Desktop runtime first and includes the official CLI 7.8.40 as a fallback. Authentication stays with Kilo. Refresh the live catalog to check availability, price and image support.

- **Editor → Kilo Desktop review** creates an editable, timestamped brief or a local contact sheet. Remove private content. Copy the image or its path and use Desktop's attachment button. Paste the brief in the selected conversation and send it there. Select **Load local sessions → Read reply → Attach to draft**. **Apply timed FX** accepts compatible structured events. The separate text button starts a new official client session after confirmation. It sends only the reviewed text. Kilo saves sessions locally and providers may retain submitted data.
- **Auto Edit** can request structured ranking and framing advice. Approval is tied to the model and job. It sends bounded transcript excerpts and timing information, optionally one contact sheet of up to nine frames. Video files, audio and local paths stay local. A provider error can fall back to local editing. Review the actual provider and reason recorded with the result.
- Supported Kilo model IDs include **nvidia/nemotron-3.5-super-vl:free**, **nvidia/nemotron-3-ultra-550b-a55b** and **particle-ai/particle-1:free**. Free access has shared limits. Free NVIDIA access is for trial use. Never submit sensitive material. Ultra requires separate paid confirmation. Catalog vision support does not guarantee successful requests. The app keeps separate text and image results per model.
- For a custom OpenAI-compatible endpoint, enter the base URL including /v1 and the model alias. Use loopback HTTP or HTTPS. Optional keys come from the process environment. FUZZLE_ENDPOINT_URL must match the endpoint before FUZZLE_ENDPOINT_KEY is attached. Offline mode blocks remote jobs.

Read the [Kilo CLI reference](https://kilo.ai/docs/code-with-ai/platforms/cli-reference), [billing guidance](https://kilo.ai/docs/gateway/usage-and-billing) and [terms](https://kilo.ai/terms).

## Components

| Layer | Responsibility |
|---|---|
| C# / .NET Framework, x64 CSC, WebView2 SDK 1.0.3537.50 | Packaged bootstrap, progress, verification, Start menu, native file dialogs, desktop shell |
| React 19.3.1, TypeScript 5.9.3, Next 16.5.3, CSS | Static production UI, no Node server on the user's computer |
| Embedded Python 3.11.9, FastAPI 0.170.6, SQLite | Authenticated loopback desktop service, one serial worker, durable jobs, versioned edits |
| Faster-Whisper 1.2.1 and CTranslate2 4.9.5 | Local Small INT8 speech, word timings, channel evidence, CPU fallback |
| OpenCV, ONNX Runtime, MiniLM | Sampled face positions, frame changes and topic retrieval |
| FFmpeg 9.1 essentials, yt-dlp 2026.12.12 | Media probe, decoding, download, compositing, timed subtitles and verified exports |
| llama.cpp b13852, llama-swap v287 | Optional managed CPU GGUF inference, a 2,048-token context and one active model |
| Original SupoClip at workstation-studio-v1 | Independent PostgreSQL, Redis, ARQ and account-based legacy workflow, retained in place |

**Models** lists optional GGUF downloads, fit estimates and installed weights. **Runtimes** distinguishes on-demand workers from existing servers. **Results** lists measured tests. Choose Qwen3 0.6B on a constrained PC before committing to larger downloads.

| Worker | Setup and limits |
|---|---|
| Bundled llama.cpp | CPU inference with a selected GGUF. Vulkan uses a separate binary and checks GPU headroom. |
| Managed llama-swap | Localhost, one exclusive group, on-demand llama.cpp and a 75 second idle timeout. External servers can use port 9292. |
| Ollama | Existing local service on port 11434. Only choose local weights. External llama.cpp can use 8080. |
| Magnitude | Existing Windows CLI in the current user's Programs/Magnitude CLI directory. Discovery uses port 10100 and /inference/v1/models. First Vulkan shader compilation can take minutes. LFM2.5 350M remains experimental. |
| AirLLM | Optional CPU bridge on port 8090. Install its separate environment from air.lock including the PyTorch CPU index under FuzzleRuntimes/Air/air beside the app installation. The bridge expects pre-split SmolLM2-135M-Instruct SafeTensors in FuzzleRuntimes/Air/AirWeights/splitted_model. |
| Sparse MoE | Use the optional Granite 1B GGUF with llama.cpp. Metal Flash-MoE requires Apple hardware. |

## Storage and recovery

- Keep assistant mode Off for primary-only operation. Custom enables bounded, disposable analysis intermediates. Auto considers pressure and space. It does not move the pagefile, copy the catalogue or cache all weights. It cannot improve every HDD workload. Use **Settings** to see usage, clear owned inactive scratch and move a library to an empty folder by verified copy.
- If a source moves, open **Moments → Source & collection → Relink** and choose the byte-identical file. If the primary is offline, reconnect it before relaunching. Keep the entire library together with its SQLite files and sidecars.
- Close the app before backups or repair. Rerun Setup at the same installation root. The installer retains the old App folder under Backups. For rollback, close the app, copy the current library and settings to a safe location, rename App to a unique holding name, then copy the known-good backup App to the original name. For schema changes, restore the corresponding library as a whole. Avoid mixing database versions.
- Windows Installed Apps removes matching application files. The library, logs, user data and rollback copies remain. Open the existing SupoClip shortcut for the independent previous installation. No changes to that service or database are required.
- If playback fails, build an editing proxy. If speech is slow, choose Eco or release resources. CUDA uses compatible installed libraries when available. Try CPU encoding for device errors. Check Reports for diagnostic files and keep them private.

## Project layout

| Folder | Contents |
| --- | --- |
| [ui](ui) | Desktop interface, timeline and OpenCut Classic modules |
| [api](api) | Local editing, transcription, model providers and exports |
| [win](win) | Windows installer and desktop launcher |
| [assets](assets) and [sounds](sounds) | Branding, effects and music |
| [tests](tests) | Editing and rendering checks |
| [docs](docs) | Screenshots, artwork and source inventory |
| [Website](../docs) | Public download page and trailer |
| [Upstream](../upstream) | SupoClip code, documentation and licenses |

## Build from source

Use a clean directory containing the checkout in a folder called **source**. Builder tools include Windows x64 .NET Framework CSC, PowerShell 7, Python 3.11, uv, Node 26 and npm. Place the exact resources listed in [inputs.json](inputs.json) under a sibling **inputs** folder, preserving relative paths. They are excluded from Git. Use the [Gyan essentials distribution](https://www.gyan.dev/ffmpeg/builds/), [OpenCV face cascade](https://github.com/opencv/opencv/tree/4.x/data/haarcascades), [Whisper Small conversion](https://huggingface.co/Systran/faster-whisper-small), [Whisper license](https://github.com/openai/whisper/blob/main/LICENSE), [MiniLM ONNX files](https://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/751bff37182d3f1213fa05d7196b954e230abad9), [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0.txt) and [llama.cpp license](https://github.com/ggml-org/llama.cpp/blob/b13852/LICENSE). Use the quantized ONNX file in Search. The build checks the file digests before proceeding.

    python source/studio/prepare.py

The script retrieves and checks pinned Python, WebView2 and inference archives, installs the pinned packages, runs npm ci and the Next production build, compiles both native executables and generates the payload, manifest and checksum in **dist**. The embedded environment is pinned by exact package versions including a tested OpenCV 4.12 / NumPy 2.4 combination that differs from the OpenCV wheel metadata. The source assembly step extracts the local station's audio-block and channel logic from the [SupoClip speech module](../upstream/station_asr.py). Rebuild the cached runtime archive when Python packages, media tools or bundled speech models change. A fresh-machine rebuild and signing are outstanding.

## Before distribution

See the [root license](../LICENSE), [upstream documentation](../upstream/SupoClip.md), [separate Fleece terms](../upstream/fleece/LICENSE) and packaged [notices](notices.html). Fleece is outside the Windows payload. Check upstream history, third-party notices, matching GPL sources for the exact FFmpeg build, speech and video permissions before distribution. Keep any distribution within applicable license terms.

## Media tools

The separate FFmpeg and ffprobe programs are unmodified [Gyan 9.1 essentials](https://www.gyan.dev/ffmpeg/builds/) under GPLv3. [Matching upstream source](https://github.com/FFmpeg/FFmpeg/tree/74e4393595) and [source archive](https://github.com/FFmpeg/FFmpeg/archive/74e4393595.tar.gz). The distributor supplies the original binary license in App/bin/LICENSE.
