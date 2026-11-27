# The Operator’s Workshop — animated agent prototype

Four selectable robots work at one calibrated desk in the bright studio or dark teal study. The application runs entirely in the browser and needs no installed packages. Its work cycles are explicitly authored demonstrations. A separate observation inspector accepts sanitized exports and displays their settled facts. **No live ETHOS or Hermes runtime is connected.**

## Open it

From the hackathon repository root, run:

```sh
cd visualizer
python -m http.server 8000 --bind 127.0.0.1
```

Then open `http://127.0.0.1:8000/prototype/`. For the retained APL archive, first change to `docs/contests/AGENTWARE-2026/Agent Visualizer` and run the same server command. All art paths remain relative to this component. The ES modules require a static server; opening `index.html` directly with `file://` is not supported. Stop the manually started server when finished. The development-session cloud preview uses the managed Sites daemon instead of this command; neither route deploys a contest application.

## The workstation and Work list

1. Choose **Preview a work cycle**. An assignment appears in **Work** as the robot receives it through the left tube. The preview button becomes **Working…** while the robot handles the sheet.
2. Expand an assignment to read its recorded steps. The row shows a **green check** when completion is recorded and an **amber warning triangle** when it has an unresolved review. A completed result with a separate pending note shows both marks. Status words accompany the symbols. Click the row again to collapse it, or focus its summary and use Enter or Space.
3. Preview another cycle to add another assignment. The examples cycle through sending a completed result, flagging intake directly for review, sending a safe result with a retained review note, and keeping a completed result on the desk. Review entries stay in the list and on the physical pile until explicitly resolved.
4. Use the robot portrait to change characters and the room thumbnails to switch between the bright studio and the teal study. Selections preserve the work list, paper pile and current gesture, including objects held in the robot’s hands. On a narrow screen, **Work** sits below the desk.

The source badge identifies **Demonstration · No live connection** on initial load. Received, Completed and Needs review appear on the workstation. The review count stays exact after the visible stack reaches eight sheets. The work history records completion, dispatch and delivery separately.

## Animation lab

**Animation lab** starts closed beneath the workspace. Open it for testing and inspection.

- **Sample controls** let you pick a specific outcome, pause and resume a cycle, stop a sample, or reset the demonstration. **Resolve one review slip** closes one identified demonstration note.
- **Pose**, **Head direction**, **Expression** and **Move the arms** expose the presets, head and chair adjustments, shoulder/elbow/wrist sliders and arm depth. Available controls depend on the robot. Pixel uses cyan eyes, Nexus coordinates its eyes and mouth, and Atlas moves its optic in the fixed opening.
- **Quiet idle personality** permits cosmetic gaze, settling, dozing and waking after the demonstration explicitly establishes idle. **Reduced motion** suppresses those movements and shortens task transitions. **Show placement guides** and **Hide character art** support visual checks.
- **Inspect saved observations** loads the synthetic example or a sanitized export. In this mode the badge reads **Saved observations · Not live**, work details show the imported facts, and any last-known or unavailable values are labeled. Absolute totals without item IDs appear as a summary. **Back to demonstration** returns to the normal preview. [Observation file format](RUNTIME_INTERFACE.md)

## Modules and measurements

| File | Responsibility |
| --- | --- |
| `index.html`, `styles.css` | Workstation, accessible expandable work rows, appearance selectors and collapsed Animation lab |
| `app.js` | Work-list presentation, preview controls, prop ownership and local demonstration choreography |
| `work-list.js` | Projects source-backed item, review and summary rows for the selected demonstration or saved export |
| `scene.js`, `scene-calibration.json` | Shared plate geometry, desk/glazing occlusion, paper/ink/pen/carrier/cap and persistent review stack |
| `pixel-rig.js`, `grips.js` | Separate chair/body/limbs, source-shell fingers, wrist contacts and palm/prop/finger ordering |
| `pixel-head.js`, `head-registration.json` | Seven frontal expressions, neutral side heads and two downward heads |
| `cast-rig.js`, `cast-registration.json` | Source-derived Nexus, Atlas and Aureus rigs and supported anatomy |
| `environment.js` | Registered dark background behind the common desk and tube foreground |
| `motion.js` | Contact inverse kinematics, grip-relative transforms and distance-based route interpolation |
| `personality.js` | Deterministic cosmetic idle samples gated by confirmed eligibility |
| `preview-state.js` | Separate demonstration receipt, completion, dispatch, delivery, review identities and role activity |
| `observations.js`, `RUNTIME_INTERFACE.md` | Strict read-only export reducer, source scope, sequencing and availability contract |
| `qa/`, `evidence/`, `work-notes/` | Proportionate integration checks, actual browser captures, rendered motion and review dispositions |

Original images remain unchanged in `../assets/`. New generated and extracted art is versioned under `../assets/continuation-20261127/`, with prompts, source hashes, extraction script and registration measurements. Nexus/Atlas/Aureus parts are source-derived candidate art; the registered study is a new generation combined with the shared foreground. The failed Aureus seated-art attempt is recorded separately and supplies no production image.

The scene is 1536 × 865. Prop poses use paper center, pen nib, and carrier center; local grip points determine where a hand meets them. Hands are drawn around their held prop. Writing marks follow the transformed nib rather than a separate simulated scribble. The reachable local-result rest is on the work mat instead of sliding a released page into the far front tray. The complete coordinates and depth order are in `scene-calibration.json`.

## Verify

From this directory:

```sh
node --test preview-state.test.mjs observations.test.mjs motion.test.mjs personality.test.mjs work-list.test.mjs
```

These focused tests cover source semantics, unknown/stale state, replay and contradictory input, kinematic contacts, route interpolation, idle eligibility and the identities, marks and details shown in the work list. They do not certify a live provider.

The development-only integration fixture runs the actual application listeners and rig through a minimal DOM/RAF adapter. It needs `@napi-rs/canvas` for DOMMatrix, available in the development runtime; the browser application does not depend on it:

```sh
node qa/choreography-check.mjs
```

It exercises all four outcomes in normal and reduced motion, continuous ownership, cap loading/closure, pause/resume/stop and manual held-prop motion. `qa/motion-contract.html` compares the pure solver's projections with the rig's composed native DOMMatrix transforms. `qa/narrow.html` is a 390 × 844 iframe for actual narrow-layout checks. Browser evidence and deterministic rendered motion are labeled separately in the checkpoint and evidence records.

## Remaining qualification

This is a layered fixed-camera renderer, not a fully modeled 3D robot. Pixel has the strongest authored head/hand coverage. Other cast rigs project their own limb segments onto the shared contacts; some reaches require modest segment scaling. Aureus reuses the gold upper-body reference and still lacks a complete seated lower-body asset. Perspective/depth at extreme manual poses, pen-play idles, richer consultation movement and final owner visual acceptance remain open. Paper rolling uses a transitional flat/rolled rendering rather than a deforming mesh.

The observation importer proves a local contract, not a connection to actual contest events. Qualifying a live source requires an identified authorized target, its event meanings, authoritative snapshots and reconnect/order guarantees. Current source findings and missing guarantees are in [RUNTIME_INTERFACE.md](RUNTIME_INTERFACE.md). No running Hermes environment, ETHOS contract or contest submission is modified by this prototype.

For exact verified scope, source hashes, independent review, browser results and the next action, continue from [CHECKPOINTS.md](../CHECKPOINTS.md).
