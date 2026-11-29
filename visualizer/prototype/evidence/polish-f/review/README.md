# Independent F1 and F2 studio review

The Windows Splatter qualification passed in Chromium 147.0.7727.15 on November 29, 2026. The desktop and narrow runs used the studio's public catalog controls and the canonical workstation in its single synthetic iframe. The [final receipt](qualified/receipt.json) records the 200 individual outcomes, four screenshot hashes, browser errors, observed lifecycle state, and SHA-256 hashes of all 79 local files served during the run. Each served file matched its on-disk bytes at the end of the run.

| Public catalog | Result |
| --- | --- |
| Modules / inventory | 9 modules, 227 unique entries |
| Playable rows | 200 of 200 exercised |
| Reference rows | 27 with conditions and no play control |
| Cases by adapter | 9 work, 14 receiving, 10 idle, 7 awareness, 16 office life, 5 desk, 8 outdoor, 35 environment, 49 sound, 7 camera, 40 pose |
| Runtime errors | Zero page errors or unexpected response errors |

## What was observed

- Search, availability and module filters exposed the expected rows. A failing child module load gave a visible retry and recovered. The normal workshop still requested its ordinary source and music configuration and started a demonstration through its regular button.
- Studio startup and playback produced zero requests for live source or music configuration, zero shared preference accesses, IndexedDB opens or DJ lock requests, and zero discovery changes. Four seeded same-origin keys remained intact. The unknown-route rehearsal showed neutral status with no courier, variant or visible paper.
- Every audio button reached the named browser synthesizer and recorded a played disposition. A native-clock pause held a moving courier at the same progress for 250 ms and resumed from that point. Stop and Reset left zero loop sources and active cue voices after 300 ms. The 0.5×, 1× and 2× visual-speed controls produced proportional courier progress through the canonical clock.
- Twelve delayed checks advanced only the child browser's animation-frame timestamps. Each of the seven camera cases reached the requested real subject. Additional work intake, both role interventions and explicit review resolution appeared in the canonical event trace. The pen adjustment required a held pen, nib clearance and a nonzero cosmetic pen angle. Earlier testing exposed the receiving camera stealing the writing closeup. The repaired case reached the writing closeup at 16,896 ms of controlled frame time.
- Hidden and page-cache lifecycle notifications cleared a held idle pen, a visible wake bird and a walking colleague. Reduced-motion receiving honored the selected Worker, room and three independent equipment styles and used the ordinary courier variant.

## Rendered review

The [desktop studio](qualified/desktop-studio.jpg) shows the stage beside searchable module groups. The [active desktop case](qualified/desktop-active.jpg) shows the selected Reginald row and his sheet beside the feeder. At 390 × 844, the [mobile preview](qualified/narrow-workstation.jpg) keeps the Worker, passing colleague, playback phase and transport visible. The [filtered mobile library](qualified/narrow-library.jpg) shows the matching accessible action. The measured mobile stage width was 368 CSS pixels, and document width matched viewport width. A second reviewer independently inspected the four images.

F1/F2 smoke coverage includes native browser playback plus targeted controlled-clock observations. Per-phase camera and movement editing, component isolation and exportable capture are F3 work. Original colleague artwork, related animation polish, combined performance and audiovisual qualification, and owner visual/listening acceptance remain future gates. The headless browser exercised the sound graph with its output muted.

## Reproduce

From `visualizer/prototype` on Windows Splatter, set `PLAYWRIGHT_MODULE` to the installed Playwright driver package and run the [browser harness](../../../qa/polish-f-studio-check.mjs) with a fresh output directory.

```powershell
$env:PLAYWRIGHT_MODULE = 'C:\Users\splat\AppData\Roaming\Python\Python314\site-packages\playwright\driver\package'
node qa/polish-f-studio-check.mjs PATH_TO_NEW_EVIDENCE_DIRECTORY
```

The final receipt SHA-256 is `524de37a3ff9b6202a9ebde06f6051390a3b632841b173f5d4f4371901242aaa`. Its tested app SHA-256 is `48374e451a22c6eb2fb64060ebcf33377a845fd092037d2199a9abc8bc496203`. The harness SHA-256 is `5c313ccad12871d9f6d8271c032fb2cc8d40c103b133a912640b20dc2131b9e9`.

## Cold standalone export

A fresh Chromium 147 profile loaded the exported studio directly from a short-lived loopback server on Windows Splatter. The server served only the exported payload. All 85 files and 13,443,533 bytes matched their manifest lengths, SHA-256 hashes and Git blobs at `ed7107de5d7f3f5db958f51934bb4f55f0b716b4`. The exporter source and release-list hashes also matched the commit. Independent recomputation returned manifest field digest `32c7ddba0f302dc84f5da4a5c804fade4eb992c4c4186206eb16ce548fc6864d`.

The browser loaded 69 distinct manifest-listed paths and exposed all 200 playable buttons. The public courier control reached [Bolt at sheet contact](export-cold/courier-contact.jpg) at 58.53% progress. The Worker control reached [Pixel owning the idle pen](export-cold/idle-pen.jpg) with the courier cleared, and Stop released the pen. There were zero missing resources, JavaScript errors, failed requests, external requests or source/music configuration requests. The [cold export receipt](export-cold/receipt.json) records the source pin, captured phases, requested paths and screenshot hashes. The [smoke driver](export-smoke.py) reads the export without changing it.
