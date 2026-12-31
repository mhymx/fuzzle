# Fuzzle 2.1 RC 5 test notes

The test PC ran Windows 11 with 16 GB of RAM and a GTX 1650 Ti with 4 GB of VRAM. These are individual measurements on one PC. Results vary with source material, background load and model state.

## Local inference

Each selector received two short timestamped examples with a known target window. The score counts matching windows. A score of 2/2 applies only to those two examples. These tests do not establish general editing quality or viral potential.

| Engine and model | Target matches | Run time, seconds | Peak process RSS, MiB | Minimum free GPU memory, MiB |
| --- | ---: | ---: | ---: | ---: |
| llama.cpp CPU · Qwen3 0.6B Q8 | 2/2 | 19.25 | 969 | 1,834 |
| llama.cpp Vulkan · Qwen3 0.6B Q8 | 2/2 | 21.92 | 1,077 | 1,277 |
| llama.cpp Vulkan · Granite MoE 1B Q4 | 1/2 | 37.20 | 1,157 | 958 |
| Ollama · Qwen2.5 1.5B | 2/2 | 43.30 | 91 | 900 |
| AirLLM CPU bridge · SmolLM2 135M | 1/2 | 104.16 | 510 | 1,569 |
| Magnitude Vulkan · LFM2.5 350M | Timed out | 402.89 | 4,183 | 969 |

Run time includes startup where needed. Process RSS excludes independent servers such as Ollama. Minimum free GPU memory measures the entire system. The figures do not isolate each model’s VRAM use. The small Qwen3 CPU model is a practical starting point on this PC. The two larger candidates, Qwen3-30B-A3B and GPT-OSS-20B, exceeded the available memory budget and have no measured score here.

Managed llama-swap changed from Qwen to Granite. A return switch encountered a memory guard. Magnitude used port 10100 and completed the model load after 247 seconds. Inference timed out. AirLLM produced a result through its local bridge but was slow.

## Kilo client

These tests sent a timestamped brief or sampled images through the Kilo client. Each row is one request. Model availability depends on the signed-in account. Free capacity and response times can change.

| Request | Outcome | Seconds | Peak client RSS, MiB | Minimum free GPU memory, MiB |
| --- | --- | ---: | ---: | ---: |
| Nemotron 3.5 Super VL · text | Selected the intended window | 20.44 | 659 | 1,996 |
| Nemotron 3.5 Super VL · reaction contact sheet | NVIDIA screening unavailable | 92.42 | 784 | 1,817 |
| Particle · reaction review | Returned the reaction and payoff | 37.70 | 746 | 2,185 |
| Particle · interview review | Returned the interview question | 37.92 | 728 | 1,768 |
| Particle · eight-frame contact sheet | Returned a selection and suggested cues | 48.25 | 767 | 1,984 |

Nemotron text worked. Visual review failed in the tested session. Select Particle explicitly for the alternative that completed the contact sheet. No paid Ultra request was made. Client memory measurements exclude remote inference hardware. Keep the local analysis route selected if no transcripts or frames should leave the PC.

## Editing and export

- A 95-second demo recording yielded three highlights using local Signals. The first selected range ran from 20.72 to 46.76 seconds. Its 26.04-second vertical export took 19.38 seconds with NVENC. The trailer shows this export. The promotional animation and timing are separate from the editor.
- A longer stream test produced a separate automatic cut in 415.53 seconds. It found the same general section as a hand-edited example. Word timing and edit points differed. That recording informed tuning, so it does not measure performance on unseen material.
- Separate reaction and interview fixtures produced playable exports. The composition tests exercised 23 transition choices, ten overlay looks, motion effects, keying, stabilization, graphics, media layers and audio mixing.
- The full published installer completed an isolated clean setup in 59.98 seconds, with Windows registration and shortcuts disabled. A separate upgrade test exercised desktop launch and preservation of the existing library.
- The installed copy ran **Stream reaction** on the 95-second recording using local Signals with no reused analysis. Auto Edit took 25.73 seconds. Export and frame verification took another 39.74 seconds. The result was exactly 60 seconds, with 1,440 H.264 frames at 1080 × 1920, AAC audio, five sound cues, six effects and a ducked music bed. The source had no face camera and none was overlaid.

See the [editor coverage report](EDITOR.md) for feature limits and the [Windows guide](README.md) for installation and recovery.
