# Polish-A qualification evidence

Frozen source: `20df416e619ea2af52b154a5d484f70e668c67f5`. See the [closeout](../../work-notes/polish-a-closeout.md) for scope and limitations.

- [Source and preservation](source-and-preservation.json), [unit log](npm-test.txt), [qualification audit](qualification-audit.json).
- [Desk browser receipt](desk/receipt.json): 61 retained stage images, 26 checks, geometry and audio data.
- [Work browser receipt](work/receipt.json): five complete cases, source gating, 19 retained images.
- [Independent visual review](independent-visual/README.md): four contact sheets and detailed receipt. Individual intermediate image hashes in that receipt describe reviewer captures summarized by the retained sheets; not every original full-size capture is included.
- [Native video](native-video/native-video.json): two retained muted recordings.
- [Primary final isolated performance comparison](performance/solo-frame-comparison.json): three repetitions in two clock modes per version, run after other browser matrices. The [earlier comparison](performance/frame-comparison.json) is retained separately, without pooling. [Native audio receipt](native-video/native-audio.json) preserves seven played contact cues.
- [Review archive](review-archive-manifest.json): earlier intermediate review, not the final source. The initial performance receipt and independent work review are retained separately.

All evidence is local or authored fixture evidence, not production-source or human-listening acceptance.


## Reproducing the checks

From `visualizer/prototype`, run `npm test`. The browser harnesses require an installed Playwright module and its Chromium browser; set `PLAYWRIGHT_MODULE` to the module path if it is not available through normal Node resolution. Each runner accepts a separate output directory, so retained evidence need not be overwritten.

```bash
node qa/polish-a-desk.mjs /tmp/polish-a-desk-reproduction
node qa/polish-a-work-browser.mjs /tmp/polish-a-work-reproduction
node qa/polish-a-review-video.mjs /tmp/polish-a-video-reproduction
node qa/polish-a-review-audio.mjs /tmp/polish-a-audio-reproduction
node qa/polish-a-review-perf.mjs /tmp/polish-a-perf-reproduction
```

Run the performance comparison by itself after other browser tests close. Its baseline resources come from the pinned Git commit, so that history and its assets must be available. Audio/video checks mute host output while retaining Web Audio scheduling; they do not replace owner listening. The portable audio runner was saved after its recorded run with import/output-path adaptations only; the exact event sequences and assertions are retained.
