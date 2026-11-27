# Pixel head implementation

Owner: Astra head-system helper. Scope: frontal expressions, viewer-relative neutral yaw, downward working/thinking poses, source registration and associated head rendering.

The front comparison sheet is 1774 × 887 RGB. Its lower-right cell has a complete clean visor and a visible neck mount. Seven other cells contain a matched set of painted cyan emission pairs. The source permits an SVG cutout of the clean cell and a visor-local optical composite without generating replacement imagery. The four independent transparent renders use different visible bounds and neck shapes. Their canvas centers cannot register these poses.

The original images are preserved. No historical seated attachment or lost isolated frontal head is assumed; integration defines a new common neck datum.

## Implemented checkpoint

Implementation lives in `prototype/pixel-head.js`. Exact source filenames, SHA-256 digests, original sizes, opaque bounds, runtime crops, flange pivot measurements and front cell coordinates are in `prototype/head-registration.json`. The renderer requires no external dependencies or additional image files.

| View | Measured shell width | Estimated flange pivot on source |
| --- | ---: | --- |
| Front blank visor | 372 px | (1544.5, 797) |
| Viewer left | 821 px | (542.5, 785) |
| Viewer right | 791 px | (544.5, 782) |
| Working down | 751 px | (527, 748) |
| Thinking down | 751 px | (527, 748) |

The clean lower-right cell is cut from the source sheet by an inset contour and retains its original black visor reflections. The module extracts the original lit eye pairs from all seven expression cells with an sRGB channel mask and moves them together inside the visor. Blink compresses/dims the active pair and preserves its gaze and underlying expression for reopening. The sleepy cell supplies its painted, nearly closed eyes. The four other views use their own baked feature shapes and hide the complete frontal group.

Each angular viewport retains the main soft alpha edge and omits the remote transparent-canvas specks. Its width is normalized to the requested shell width with uniform scale; the original shape and neck displacement survive. The downward source differences are primarily eye height/intensity and modest pitch. The retained turn source views are deliberately neutral. The module handles geometry and immediate partial poses; choreography and source-driven gating belong to the caller.

## Verification

The JavaScript passed `node --check`. A module-driven SVG render exercised seven expressions, paired blink and all four angled views on alternating dark teal and pale tan grounds. All twelve rendered recognizable source heads with centered mounts, visible cyan eyes, natural visor highlights and clean backgrounds. A state round trip checked gaze, tilt and blink restoration. Instance destruction removed the entire head. The images were rendered through Sharp/librsvg. The installed Chromium launcher pointed at a missing executable, so this isolated check did not certify browser playback.

The temporary QA contact sheet is `/tmp/visualizer-head-qa/rendered.png`. Source assets were read without modification.

## Independent review of the rig and workstation

This review covers the other contributors' rig and scene modules. No changes to those modules were made by this reviewer.

- The initial rig used one shared `armDepth` for both chains. That prevented a documented one-arm-in-front, one-arm-behind pose. Reported to the parent for per-side support and a mixed-depth render check.
- The initial scene restored the tray lips above props but omitted the near tube glass and brass collars. The scene author added glass and collar passes during review. Independent integrated rendering confirmed the capsule disappears behind the upper left brass coupling.
- The local-result rest is centered at y=752. Its sheet's nearest edge lies at approximately y=721. Summing the rigid arm segment lengths with the maximum possible shoulder height over permitted lean/recline yields a most generous fingertip reach of y<671 and grip reach of y<656, even before joint limits reduce it. A supported sliding transfer or a clearly identified settled reconstruction is needed if the tray remains at that location. Contact must be checked in choreography as well as still frames.
- A missing review total renders an em dash and hides the physical stack. The host must preserve known unresolved membership on partial observations or reconnect while clearly communicating unavailable/last-known evidence.
- A fresh integrated rendering of the installed three modules confirmed the seated attachment, torso/head transition, independence of the two physical role panels, distinct intake/output areas and readable capped review stack. The example has eleven pending entries and eight visible sheets. Neither the static render nor the source-only pass tests live browser input or timing.

Integrated QA scratch image: `/tmp/visualizer-head-qa/assembled.png`. Browser acceptance still needs normal/flagged pickup, readable deposit vs duplicate paper, writing nib contact, pen interruption, side-depth switching at clearance, actual right-tube loading, unavailability and reduced-motion behavior.

The rig author added independent arm-depth controls. An independent mounted-module check verified left/front with right/behind, numeric-only updates retaining each depth, reversed side assignment and a common front reset. The root plans a supported slide for local completion. The preview fixtures supply known queue membership; handling a future live observer remains outside this local setup.

## Independent review of the local event reducer

The reducer preserves distinct Received/Completed identities and keeps dispatch separate from local completion, but the initial candidate had three reproduced semantic gaps.

1. A was working. A separately identified completion for B updated the global count and also changed A's visible paper/phase. Dispatch and delivery for B then cleared A's active sheet. An unrelated review opening similarly commandeered the visible phase. Global totals and membership should update independently of selected paper and hands.
2. Re-observing a previously accepted flagged item under a different observation ID returned the paper to INTAKE and reopened its explicitly closed review entry. Event-ID equality alone did not protect the item/review transition.
3. The initial flagged fixture added the directly routed review entry at intake, while its same sheet was still on the printer. Its later review.open event therefore had no pile growth. The physical deposit and source membership need separate timing or a shared deposit boundary to avoid showing both sheets.

Findings and reproductions sent to the root owner; this reviewer made no changes to the reducer.

## Recheck of repaired event and control candidates

The nine focused reducer tests passed, including unrelated completion/dispatch/delivery/review while a paper is active, repeated flagged intake after review closure, and membership beginning at the separate review event. Reducer candidate SHA-256: `69809b244fd36e2687b12aadbe387ac7e9698855d451b336ee46fe41ff659bd0`.

A DOM event harness mounted the actual scene, rig, head, reducer and app modules with the actual HTML controls. It reproduced the previously failing rapid Blink → tilt-slider action and confirmed that the eyes reopen while keeping Happy and the prior rightward gaze. Happy → Left → Front returned to neutral. Descriptions changed immediately for Happy, neutral yaw and Thinking hard. Gaze worked on the front and was disabled on the turned view. The authored -95.7° shoulder target now fits the ±110° range. The SVG head itself received neither an action listener nor an aria-pressed state after the button-selector repair. The root owner separately verified the browser interaction.

Tested app SHA-256: `a2d182d8ed50059e0573069c553af15ef040fdf24bda9104d1cde58f3a4a8b6e`. Tested HTML SHA-256: `a688db09e1dacab3df94a2944186e7dea5781c9f2247d63490739c98e689e8bf`.
