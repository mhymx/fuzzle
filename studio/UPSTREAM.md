# Fuzzle 2.1 for Windows

Fuzzle builds on [SupoClip](https://github.com/FujiwaraChoki/supoclip/tree/49af82b786862a993491d0115f844cc9fecef986) · [Website](https://www.supoclip.com/) · [License](../LICENSE)

The desktop service runs the following SupoClip Python components in process. They live in `api/supo`.

| Desktop file | Original backend code |
| --- | --- |
| language, units, opening | workflows/language.py, workflows/units.py and media/sentence_bounds.py |
| spoken_passages, action | spoken_passages.py and media/action_window.py |
| selection | candidate overlap and coverage from ai.py |
| cleanup, clip_cleanup | media/timeline.py and clip_cleanup.py |
| broll, broll_overlay | broll.py and media/broll_overlay.py |

Fuzzle supplies local speech, activity measurements and files to these algorithms. Its own offline scoring estimates hook, engagement, value and shareability, each out of 25. Scores help sort clips and do not predict views. Optional provider review can put a different clip first. Batch selection combines time coverage and a search for nonoverlapping intervals. Fuzzle queues exports one at a time.

The installer does not deploy SupoClip's hosted service, database, workers, stock accounts, social publishing or Fleece. B-roll matches English transcript keywords against user-supplied filenames or dialogue near alternate shots. Check the suggested shots and keep the originals accessible. Speaker pan relies on detected faces and available stereo cues. It can miss speakers. Pause and filler cleanup needs timed words and supports up to 20 kept sections.

The timeline uses [OpenCut Classic](https://github.com/OpenCut-app/opencut-classic) modules as documented in [Editor](EDITOR.md). Graphite adapts the [OpenCut desktop dark palette](https://github.com/OpenCut-app/editor/blob/e668010778568641babef2cc40be4703ae6916d6/apps/desktop/src/theme.rs) under its [MIT license](api/supo/OpenCut-LICENSE.txt). The separate Rust desktop shell is not embedded.

## Verify with the Windows runtime

Use a disposable folder for each run. The first test needs a spoken recording with several distinct topics and a cutaway named for a word used in the middle of a clip. The second generates its own silent motion test.

```powershell
python tests/batch_e2e.py APP TEST_FOLDER RECORDING CUTAWAY
python tests/many_e2e.py APP SECOND_TEST_FOLDER
```
