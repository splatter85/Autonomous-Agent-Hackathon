# The Operator’s Workshop — animated agent prototype

Four selectable robots work at one calibrated desk in Bright studio, Teal study, Orbit observatory or Glasshouse atelier, with independent desk and tube finishes. The application runs entirely in the browser and needs no installed packages. Its work cycles are explicitly authored demonstrations. A separate observation inspector accepts sanitized exports and displays their settled facts. **The canonical static preview starts without an ETHOS or Hermes connection.** The entry-owned adapter can attach an explicitly configured read-only feed.

## Current delivery and entry packaging

The combined source brings Package I Phase 2 into the H controls branch. It retains the desk run switch, source-backed paper handoff and writing, room-specific sky and rain, hand-supported rest poses, and the Animation lab timeline. Source-backed paper handoff and pen pickup take precedence over optional music motion.

**Upstream isolated engineering release: Package I Phase 2, runtime `b021dd4961e4768822f4d1619549cc0f617c0629`.** [Complete delivery](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE2-DELIVERY.md) and [qualification](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE2-QUALIFICATION.md) cover six original lighting/fog looks, authored comedy and solos, Bell/Worker answers, bounded scheduling, repaired floor/work-priority defects and independent actual-motion review. On Windows Splatter, open [the Workshop](http://127.0.0.1:58026/prototype/) or [the Studio](http://127.0.0.1:58026/prototype/test-studio.html). Qualified A–H and I Phase 1 copies, earlier previews and both live desks retain their own releases. AV16 and owner visual/listening/fatigue acceptance remain separate.

The dense neon quartet measured 16.7–16.8 ms p95 frame intervals versus Phase 1's 8.4 ms on this host, with one 33.3 ms interval. Idle and measured landed-writing p95 remained 8.4 ms. The bounded six-minute session cleared theater ownership while whole-viewer heap grew; the delivery report preserves these limits and the first interrupted session.

C21 preserves the qualified Package D runtime and adds independently verified packaging. The [C21 closeout](work-notes/c21-closeout.md) and [evidence index](evidence/c21/README.md) distinguish engineering qualification, native filing, publication, actual destination checks and remaining acceptance. Use the [distribution guide](../RUNTIME_DISTRIBUTION.md) to export a commit-pinned viewer for either entry. Runtime and animation changes remain canonical; each desk's read-only adapter stays with that entry. A release copy can be served independently and does not depend on the canonical checkout at run time.

The actual Hermes Stage4 destination has been independently checked. The later Hermes adapter passed a bounded real source-to-screen check and poll recovery; [coverage, consistent-cut and restart qualification](work-notes/c21-adapter-qualification.md) remain open. The default static observation configuration remains disabled.

## Open it

From the hackathon repository root, run:

```sh
cd visualizer
python -m http.server 8000 --bind 127.0.0.1
```

Then open `http://127.0.0.1:8000/prototype/`. For the retained APL archive, first change to `docs/contests/AGENTWARE-2026/Agent Visualizer` and run the same server command. All art paths remain relative to this component. The ES modules require a static server; opening `index.html` directly with `file://` is not supported. Stop the manually started server when finished. Current development and qualification use the isolated Windows Splatter worktree and loopback Chromium servers. Historical B/C measurements were made on the Mac; their complete archive has been verified on Splatter. D1 uses fresh paired Windows measurements. C7 used a separate cloud preview. These review routes do not deploy a contest application.

## The workstation and Work list

1. Choose **Preview a work cycle**. An assignment appears in **Work** as the robot receives it through the left tube. The preview button becomes **Working…** while the robot handles the sheet.
2. Expand an assignment to read its recorded steps. The row shows a **green check** when completion is recorded and an **amber warning triangle** when it has an unresolved review. A completed result with a separate pending note shows both marks. Redundant subtitles stay collapsed; status and source details remain accessible on expansion. The compact ledger scrolls within a bounded height. Click the row again to collapse it, or focus its summary and use Enter or Space.
3. Preview another cycle to add another assignment. The examples cycle through sending a completed result, flagging intake directly for review, sending a safe result with a retained review note, and keeping a completed result on the desk. Review entries stay in the list and on the physical pile until explicitly resolved.
4. Use the circular robot portrait to open the other headshots and the room thumbnails to select a setting. Desk and tube finishes are independent. A manual robot choice waits for a safe boundary when work owns a prop and disables automatic rotation. The Sound & behavior preference can re-enable rotation between completed cycles. Appearance never changes worker identity or factual work. On a narrow screen, **Work** sits below the desk.
5. Select **Sound off** to enable the workshop’s local sound. It starts muted on every page load. Tube travel follows the left/right position of the carrier; printing, paper, nib and mechanical cues follow the actual demonstration. Director has a distinct two-note buzzer and Continuity is substantially quieter. The label and pressed state show whether sound is enabled; an unavailable audio device leaves the visual preview usable.

The source badge identifies **Demonstration · No live connection** on initial load. Received, Completed and Needs review appear on the workstation. The review count stays exact after the visible stack reaches eight sheets. The work history records completion, dispatch and delivery separately.

## Animation lab

**Animation lab** starts closed beneath the workspace. Open it for testing and inspection.

- **Sample controls** let you pick a specific outcome, pause and resume a cycle, stop a sample, or reset the demonstration. **Resolve one review slip** closes one identified demonstration note.
- **Pose**, **Head direction**, **Expression** and **Move the arms** expose the presets, head and chair adjustments, shoulder/elbow/wrist sliders and arm depth. Available controls depend on the robot. Pixel uses cyan eyes, Sonny coordinates his eyes and mouth, and Atlas moves its optic in the fixed opening.
- **Quiet idle personality** permits cosmetic gaze, recline, hand-supported resting where reachable, pen taps, dozing and waking after explicit idle with an empty evidenced queue. Stop and new work return decorative props. Saved imports remain static; an authorized maintained fixture or producer must supply current idle evidence. **Reduced motion** suppresses those movements and shortens task transitions. **Show placement guides** and **Hide character art** support visual checks.
- **Sound & behavior** contains separate master, machinery, foley, robot and role volumes. **Working personality** controls optional glances, thoughtful vocalizations, humming and small pen adjustments. **Long work** extends an explicitly labeled demonstration to expose the working behaviors. The three **Demo** event buttons insert a simulated queued assignment or role signal; they never represent an actual connected agent.
- **Inspect saved observations** loads the synthetic example or a sanitized export. In this mode the badge reads **Saved observations · Not live**, work details show the imported facts, and any last-known or unavailable values are labeled. Absolute totals without item IDs appear as a summary. **Back to demonstration** returns to the normal preview. [Observation file format](RUNTIME_INTERFACE.md)

## Awareness and local sound

Eyes lead registered head turns toward the intake, held page, work surface and outgoing capsule. Atlas’s optic moves independently inside its fixed aperture in front, sideways and downward views. A queued demonstration arrival can attract the robot’s gaze while the current nib remains on the page. The active sheet and work owner stay unchanged. Pixel is the most playful, Sonny more measured, Atlas led by its optic, and C-3PO the most restrained. Stable internal rig IDs remain pixel/nexus/atlas/aureus.

Primary choreography owns hands and objects. Environmental reactions affect head and gaze; optional acting is composed over that pose. Pen play is permitted only during a lifted-nib interval and returns to the original grip before writing resumes. Confirmed idle retains the existing relaxation, doze and wake behavior. Neither a cosmetic glance nor a hum emits a receipt, completion, consultation or other factual event. Imported observations remain settled and silent. The separately supplied Hermes adapter and its current qualification are described above.

The sound families are original, seeded synthesis in `sound.js`, with four variants and cast-specific robot voices. They require no downloads, paid service, model API or ongoing connection. [Sound provenance and reproducible recordings](work-notes/sound-av11.md) preserve source hashes, authoring details, recipes and measured levels. Pause, stop, reset, appearance changes and browser visibility changes cancel or fade active sound without a replay backlog. Reduced motion suppresses decorative cue bursts while preserving explicit role indicators.

## Automatic soundtrack

Open [music setup](music-setup.html) to choose the Idle, Work ramping up, Working hard and Country folders. The first three folders control workload pace. Country tags songs by their content identity; a song can also belong to a workload folder. Country-only songs rotate in after two ordinary songs at an eligible workload, or immediately if that workload has no playable tracks. Choose eligibility during setup, save, then reload the Workshop at the same address and browser profile. In **Audio**, adjust **Music volume** or press **Next track** once to ask the DJ for a transition. The button becomes available again when the next song starts. **Weather** sets the volume of weather effects separately. A deliberate nonzero Music volume adjustment also recovers browser autoplay permission. Music is stored as local byte-backed blobs and does not depend on the original folder remaining in place. Cowboy hats follow an actually audible Country track, with physical dressing and safe hand ownership.

When a local Workshop server supplies the PC's shared library, Workshop uses those selections in every browser profile and leaves any saved browser selections available for other Workshops. The private library stays outside the Viewer release. Music volume and browser autoplay permission still belong to the current site and browser profile. Empty collections keep the soundtrack silent.

Package F measures repeated bass attacks in the playing soundtrack to add small head movements during eligible quiet idle and head-down work. Pixel, Sonny and C-3PO move at the neck; Atlas moves its optic within the fixed shell. The working response is smaller. No BPM tags are required. Sustained bass and treble-only passages do not run a nod on a timer. Music volume zero, pause, Stop, hidden pages, reduced motion, manual posing and higher-priority interactions clear the response; stale, unknown and imported source activity never supplies eligibility. Workshop effects and Music volume remain independent. A reliable measured pulse permits a compatible beat-aligned transition; unsuitable timing falls back to a smooth fade. Current workload evidence controls energy and expires with its source heartbeat. Saved exports never drive music. [Setup details and measured limits](work-notes/c18-a2.md).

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
| `environment.js` | Four registered rooms and independent compatible desk/tube materials |
| `motion.js` | Contact inverse kinematics, grip-relative transforms and distance-based route interpolation |
| `personality.js`, `c18-idle.mjs` | Gated idle poses, decorative pen ownership, wake events, work pace and cast rotation |
| `awareness.js` | Seeded working reactions, target projection, eye-first head blending and grip-safe pen adjustment |
| `sound.js` | Original cue synthesis, stereo buses, envelopes, deduplication, quiet budget, cancellation and audio failure recovery |
| Automatic DJ and C18 setup modules | Automatic soundtrack, workload evidence, track transitions, tab ownership and browser-local owner music setup |
| `cinematic-rig.js`, `scene-finishing.js` | Source-derived cast fingers, seated Aureus support, restrained desk shadows and tube reflections |
| `preview-state.js` | Separate demonstration receipt, completion, dispatch, delivery, review identities and role activity |
| `observations.js`, `RUNTIME_INTERFACE.md` | Strict read-only export reducer, source scope, sequencing and availability contract |
| `qa/`, `evidence/`, `work-notes/` | Proportionate integration checks, actual browser captures, rendered motion and review dispositions |

Original images remain unchanged in `../assets/`. New generated and extracted art is versioned under `../assets/continuation-20261127/`, with prompts, source hashes, extraction script and registration measurements. Nexus/Atlas/Aureus parts are source-derived candidate art; the registered study is a new generation combined with the shared foreground. The failed Aureus seated-art attempt is recorded separately and supplies no production image.

The scene is 1536 × 865. Prop poses use paper center, pen nib, and carrier center; local grip points determine where a hand meets them. Hands are drawn around their held prop. Writing marks follow the transformed nib rather than a separate simulated scribble. The reachable local-result rest is on the work mat instead of sliding a released page into the far front tray. The complete coordinates and depth order are in `scene-calibration.json`.

## Verify

From this directory:

```sh
npm test
```

These focused tests cover source semantics, unknown/stale state, replay and contradictory input, kinematic contacts, route interpolation, idle eligibility and the identities, marks and details shown in the work list. They do not certify a live provider.

Current B/C results are consolidated in [the B/C closeout](work-notes/polish-bc-closeout.md): 193/193 package tests, the combined browser suites, full-cast captured-frame audit, native recordings and isolated performance comparison. Historical [C19 results](work-notes/c19-closeout.md), its [defect register](work-notes/c19-defect-register.md) and [evidence index](evidence/c19/README.md) record the then-current 131 tests and targeted visible Chrome checks before C20. Those earlier counts and the [C18 results](work-notes/c18-closeout.md) are preserved as history, not the current pickup.

The frozen C16 runtime passed 113 tests, and the later test-only streaming regression brought the suite to 114/114. See the [final C16 qualification index](evidence/c16-recovery-qualification/README.md). The historical C12 AV11-AV15 source had 62 focused cases, including sound permission/graph recovery, cancellation, cue coalescing, gaze bounds, event priority, independent working behavior and cast finger projection. The browser qualification driver uses Node 22+ and an installed Chrome executable, with an isolated temporary profile and loopback server. Supply `CHROME_PATH` or `--chrome` if Chrome is not found automatically. Use a fresh output directory to preserve earlier evidence:

```sh
node qa/av15-browser.mjs --headed --mute-audio --jobs 4 --out evidence/av15-new-run
node qa/av15-audit.mjs evidence/av15-new-run
```

The 64 cases cover every robot, room, outcome and motion preference. Additional checks cover queued intake during writing, role bursts, extended work, interruption, appearance changes, browser visibility, denied audio, missing art and saved-source transitions. Recording captures actual Chrome compositor frames with the production post-master stereo track; it is labeled separately from deterministic SVG renders and from physical-device listening. [AV15 evidence](evidence/av15/README.md) describes the initial findings, repairs, final source pins and reproduction commands.

The optional development integration fixture runs the application listeners and rig through a minimal DOM/RAF adapter. It needs `@napi-rs/canvas` for DOMMatrix, which was absent in the C19 checkout; C19 used the ordinary suite and installed Chrome and does not claim a pass for this optional harness. The browser application does not depend on it:

```sh
node qa/choreography-check.mjs
```

It exercises all four outcomes in normal and reduced motion, continuous ownership, cap loading/closure, pause/resume/stop and manual held-prop motion. `qa/motion-contract.html` compares the pure solver's projections with the rig's composed native DOMMatrix transforms. `qa/narrow.html` is a 390 × 844 iframe for actual narrow-layout checks. Browser evidence and deterministic rendered motion are labeled separately in the checkpoint and evidence records.

## Remaining qualification

This is a layered fixed-camera renderer, not a fully modeled 3D robot. Pixel has the strongest authored head/hand coverage. Other cast rigs project their own limb segments onto the shared contacts; some reaches require modest segment scaling. Aureus now has a source-derived seated waist/upper-thigh projection behind the desk, but the source does not supply complete below-desk legs or a rear view. Extreme manual poses and hidden anatomy remain outside the qualified demonstration. Paper rolling uses the preserved continuous projected curl, not a deforming mesh. C19 adds a path-checked native hand contact for Sonny's cheek support and reachable Sonny/C-3PO hat transfers, corrects Atlas's crown and reading position, and clears the temporary contact on interruption. Pixel retains a handheld hat presentation when its supported path cannot reach the crown.

The real browser recordings have measured signal, stereo, timing and level checks. This ChatGPT session could not listen to audio, so headphone/speaker audition, subjective sound fatigue and Rick’s visual acceptance remain explicitly open. AV11 and AV15 remain active for that listening gate. AV16 is the actual ETHOS connection stage; AV17 is integrated regression and owner acceptance.

The observation importer proves a local contract, not a connection to actual contest events. Qualifying a live source requires an identified authorized target, its event meanings, authoritative snapshots and reconnect/order guarantees. Current source findings and missing guarantees are in [RUNTIME_INTERFACE.md](RUNTIME_INTERFACE.md). No running Hermes environment, ETHOS contract or contest submission is modified by this prototype.

For exact verified scope, source hashes, independent review, browser results and the next action, continue from [CHECKPOINTS.md](../CHECKPOINTS.md).

### Source-pinned C16 browser qualification

Run `node qa/av15-browser.mjs --headed --mute-audio --out PATH_TO_NEW_DIRECTORY` from the committed prototype. This opens isolated visible Chrome and mutes physical audio output during automated measurements. The runner serves the selected Git revision's visualizer files to Chrome over loopback. It stamps each case with run, browser, source commit/tree and version, and records the case SHA-256s in `run-manifest.json`. A current run applies the same 80 ms cue-to-frame limit in the matrix and recorded case. The grip test measures actual rendered prop and finger-layer transforms and runs a deliberate translated-layer control. `--only contact` runs that control alone.

Recheck a complete new matrix with `node qa/av15-audit.mjs EVIDENCE_DIRECTORY`. Use `--write` only to create a new audit file in the chosen directory. Recheck the read-only C12 archive explicitly with `node qa/av15-audit.mjs evidence/av15 --historical`. The historical archive and the partial [C13 first attempt](evidence/c13-review-repairs-initial/) remain separate from current qualification. Encoded browser media and timing measurements leave listening/fatigue and owner acceptance open.

### Maintained observation setup

The optional maintained reader starts disabled. Enable the operator-pinned configuration on the workshop's numeric loopback origin. It reads one configured producer and scope, labels authored fixture provenance and retains last-known values after an expired or rejected publication. The checked-in fixture carries fixed original timestamps for automated checks. Actual ETHOS receiving and destination qualification remains open. [Observation transport contract](RUNTIME_INTERFACE.md#c16-maintained-publication-reader)

### Current B/C polish checkpoint

Production `e1e17ee0df071a55c2392aa8092db85de3897df5` adds credible viewer-right paper intake for Pixel/Sonny and keeps the better qualified Atlas/Aureus intake and all outbound routes. P16 **A confidential squeak** and P24 **The cart has second thoughts** reuse existing props, preserve each character's timing and vary on later qualifying encounters. Optional stories yield immediately to work/source priority and clean up through the existing ownership and sound mechanisms. Manual versions are labeled under Animation lab → Decorative previews and do not unlock discoveries.

The Director still decides at no more than 4 Hz. The journal contains 25 discoveries; its existing counts drive the two new encounter variants. No extra network/inference or scheduler is used. The [consolidated closeout](work-notes/polish-bc-closeout.md) and [evidence index](evidence/polish-bc/README.md) contain exact pins, tests, independent image reviews, native media and performance limits.

Reproduce the combined checks with `qa/polish-bc-qualify.py` groups `regression`, `visual`, `native` and `performance`, using a fresh absolute output directory per group and an installed Playwright module. Run performance alone after screenshots and decoders stop. The visual group reuses the existing audit tools, with 32 ms phase/ownership/depth boundaries and a second-natural-encounter audit. These engineering checks remain separate from actual ETHOS source and human listening/visual acceptance. D, replay, sandbox Start/Stop and main integration are not part of this checkpoint.


## Automatic closeups (D1 / P34)

The ordinary live and disconnected Workshop uses a fixed wide scene regardless of **Cinema**, writing phase or Work-panel visibility. Automatic closeups are available only in the separate Animation Test Studio; the normal **View** panel does not offer them. In Studio, a rehearsal can prime the camera explicitly. The operating-system reduced-motion preference still prevents camera motion.

The workstation stays wide for at least 20 seconds initially and at least 55 seconds between visits. Normal-speed writing has a short 650 ms approach, 550 ms hold and 650 ms return, beginning only after the first landed nib. Safe duck, keepsake, wrist and registered window moments use an 850 ms approach, 2.2-second hold and 1.05-second return. Every occurrence is consumed once; an event skipped during a quiet interval does not queue for later replay. Cast-specific fixed compositions retain the face/optic, hands, paper or object. The window composition includes the surrounding architecture.

User input, Stop/pause, source priority, active Director/Continuity, cast/room changes, hidden pages and active artwork failure take precedence. Pointer activation and keyboard focus hold the current physical target position; activating the target returns the camera after the existing action. Hitboxes use the same frame's SVG screen transform. The scene still uses the original artwork and rig; no new drawing engine, animation loop, service or camera timer is introduced.

Camera nominations describe actual rendered actions. The existing work choreography is an authored demonstration. Saved/imported observations remain settled, and attached-source decorations require accepted current idle evidence. A camera event creates no work record, role activity, discovery or sound. P40 physical status navigation now shares these camera safeguards.

The pure controller is in presentation-camera.mjs, and fixed composition/eligibility is in presentation-shots.mjs. The app owns source, transport and input gates. P40's native physical buttons share the target freeze and reproject after camera changes. Opening Work details holds automatic closeups wide until the inspection ends.

See the [D1 closeout](work-notes/polish-d1-closeout.md), [defect record](work-notes/polish-d1-defects.md) and [source-pinned evidence](evidence/polish-d1/README.md). Focused reruns use npm test, qa/polish-d1-browser.mjs (including --edges), qa/polish-d1-edges.mjs and qa/polish-d1-native.mjs (--video or --perf). All QA runs on Splatter; keep full media in the existing Windows audit archive and retain its manifests.


## Physical work details (D2 / P40)

Select the **Pending plaque under Intake**, **Completed counter**, **Dispatch outlet**, **Needs review plaque**, **Director**, or **Continuity** to inspect the corresponding information in the existing Work panel. The inactive role plates carry neutral engraved names; only evidenced current activity illuminates them. Inspecting a plate never starts or instructs an agent.

The panel's **Show** selector offers the same destinations plus **All work**. Use **Work details** in the header when a closeup has cropped a plate out of view. **Return to workstation** or Escape returns focus to the most recently used physical/header control. An inspection opened in Cinema reveals the reader below the scene and preserves Cinema. A later Escape exits Cinema through the existing control. Native selector arrow keys retain their focus. Mouse hover, keyboard outlines and touch-sized targets use the rendered camera transform; a held press keeps that transform through activation.

Intake distinguishes pending submissions from cumulative received work. Completed requires independent completion evidence. Dispatch lists observed transfer identities, including an explicit unavailable work association where the source does not bind one; a delivery alone does not establish a dispatch. Review slips keep their own identities. Director and Continuity each show their own current, last-known or unavailable state and original facet position. Role history is not synthesized from generic event labels.

Known empty, unavailable, last-known and totals without named items remain distinct. Source identity, run, worker, queue and original position accompany observed results. These are read-only views of the same accepted source as the main ledger. Filtering happens before the existing 50-row pages and 20-line detail limit. Changing the inspected facet leaves work records, counts, source cursors, role activity and discoveries intact.

The source projector is `work-list.js`; physical bounds and projection are in `physical-status.mjs`. The existing animation loop and a resize observer update placement only when the camera/layout changes. There is no added renderer, polling source, animation loop or backend command. Native HTML controls are outside the SVG image's accessibility subtree. Browser qualification includes emulated touch; assistive-technology speech and physical-device audition remain separate.

[Package D engineering closeout](work-notes/polish-d-closeout.md) · [D2/D3 evidence](evidence/polish-d3/README.md) · [Independent input review](work-notes/polish-d2-qa.md). Reproduce scoped inputs with `node qa/polish-d2-browser.mjs ABSOLUTE_OUTPUT`; combined visuals with `qa/polish-d3-visual.mjs`; native recordings or isolated paired timing with `qa/polish-d3-native.mjs`. Follow each driver's usage and keep timing runs separate from other qualification loads.

## Receiving and delivery — Package E

Use the Intake, Incoming pipe and Outgoing pipe selectors to choose equipment independently; legacy designs remain available. The arrival selector chooses email or a physical desk drop for the demonstration work cycle. Animation Lab can preview either route, an explicitly unknown route, or any of the twelve named courier variants without adding work facts.

Actual maintained receipts animate only when a new accepted source occurrence includes qualified original capture evidence. Snapshots, imports and reconnects remain quiet; unavailable route data stays neutral. Delivery presentation is bounded and cannot delay source counters or change Worker/review/destination facts. The default source stays disabled. Reduced motion and Stop remain respected.

[Package E implementation and limits](work-notes/polish-e-closeout.md) · [Actual rendered/motion qualification](evidence/polish-e/qualification/README.md) · [Runtime source contract](RUNTIME_INTERFACE.md#av20--package-e-optional-original-capture-evidence) · [Pinned distribution](../RUNTIME_DISTRIBUTION.md).

## Animation Test Studio (Package F)

Open [test-studio.html](test-studio.html) for the searchable, ten-module rehearsal page.
It uses this same canonical renderer in explicitly isolated synthetic mode, with 240 direct controls
and 27 documented coupled/source conditions after Package I Phase 2. Select a case, choose scene settings, then Play or Replay.
Pause/Resume and 0.5x/1x/2x affect visual playback; sound auditions retain natural timing.
Stop and Reset clear the synthetic run. The standalone Studio has an optional
bundled automatic DJ in the outer page, separate from animation playback and
off by default. Captures do not drive or record the soundtrack. Source
attachment and sandbox desk jobs are disabled.
Normal viewer settings and discovery history are untouched.

Use **Inspect** to switch between the full scene, Worker, receiving, office and gathering views. Solo inspection preserves the canonical layer geometry. Supported finite events offer timed bookmarks, a three-frame capture batch and silent Repeat. Timed capture plays every intermediate frame before freezing at the target; it does not reconstruct a pose by jumping a timer. Work cycles use ordinary playback and manual pause/capture. The bounded gallery holds 24 frames and downloads full-resolution PNGs, a contact sheet and a JSON record of the selected context, observed phase and prop ownership.

The office scenes now use three original supporting colleagues: tall plated **Lark**, broad wheeled **Spool**, and compact single-iris **Pip**. A Spool service variant keeps the fourth birthday station. The coffee and birthday performances retain their established timing, with visible cups, reachable copier contacts, unobstructed banner grips and physical table handling.

Package G adds `office.country-hat` and `office.smoke-break`, and extends `office.desk-pop` with continuous forward bookmarks through the flash, recoil/casing, impact, falling chips, lowered board, ten-second hold, retraction and full stow. Studio keeps its soundtrack and source disabled; these rehearsals do not change saved owner music or the normal counter. The copier remains in every ordinary room independently of temporary office scenes.

[Package G closeout](work-notes/polish-g-closeout.md),
[Package G delivery](evidence/polish-g/delivery-final.md),
[original F inventory](work-notes/polish-f-event-inventory.md),
[Package F closeout](work-notes/polish-f-closeout.md),
[final delivery](evidence/polish-f/delivery-final.md), and
[historical F1/F2 handoff](work-notes/polish-f-handoff.md).


## Comprehensive visual inspection (Package H)

Package H extends the existing capture utility and this Studio with Face and expression, Hands and prop contacts, and Effects and hanging board views. Fourteen continuous capture recipes include approval, party hat, popper, blower and fireworks, with celebration and story batches. Choose the headwear view for a raised hat; a face-only crop intentionally has a tighter frame. The gallery remains bounded at 24 frames.

The [animation inventory](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/work-notes/polish-h-animation-inventory.md) covers 234 Studio entries and ten ordinary-viewer companion routes. The [reusable audit guide](qa/animation-audit/README.md) documents per-event, per-character, category and full capture; exact forward landmarks; projected contact crops; occurrence variations; native WebM recording; and decoded motion review. It preserves the previous visual-audit entry point.

[Quality report](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/work-notes/polish-h-closeout.md), [source-backed defect register](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/work-notes/polish-h-defect-register.md), [campaign](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-H/README.md) and [delivery receipt](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-h/delivery-final.md) distinguish executed coverage, independent visual acceptance, final source and owner gates. Package H retains the existing art, finite runtime ownership and source-backed work semantics.

## Music performance choreography (Package I Phase 1)

In [music setup](music-setup.html), Boy Band and K-Pop are independent entertainment folders beside Country. Idle, Work ramping up and Working hard remain workload collections. Files stay deduplicated in the existing browser-local library. Configure allowed workloads for each genre without treating membership as agent activity.

In the ordinary Workshop, a supported rhythmic section of the actual audible deck can admit a short routine: Boy Band **Side Pocket, Walk-Up, Corner Answer**, or K-Pop **Switchframe, Prism Relay, Compass Turn**. Two, three or four robots use left/right/split entrances, formation changes, finale holds and rhythmic exits. Walker shoes retain planted supports; wheeled robots roll and steer. Atlas and Aureus use wider rear-floor sightlines.

The Worker alternates individual shoulder lifts and coupled elbow motion, visibly at rest and subtly during writing. Original hand/pen/paper matrices stay registered. Nexus settles into a bent-arm rest; local writing groove starts after nib landing. Intake, active or unproven Director/Continuity state, competing ownership, mute/suspension, lost rhythm, changed deck/source/room/cast, reduced/hidden presentation, Stop/Reset and disposal take priority over the new performance.

Studio's **Music performance** category supplies 15 synthetic 120 BPM rehearsals for scores, formations, entrances, Worker idle/working and interruption. **Dancers and floor** spans the wide quartet; solo/capture preserve its geometry. Working capture labels describe the passage; use the normal-speed 17,000 ms contact bookmark to inspect the nib and sheet. Studio does not open owner music or a live source.

Core owners are `music-performance.mjs`, `performance-beat-grid.mjs` and `worker-groove.mjs`, integrated through the existing DJ, rigs, application loop and Studio. [Research](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/RESEARCH.md), [delivery](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/DELIVERY.md), [independent qualification](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-i/qualification/README.md) and [Phase 2 handoff](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE1-HANDOFF.md). This historical Phase 1 boundary is extended by the completed Phase 2 below.


## Theatrical performances and comedy (Package I Phase 2)

The six original routines now combine with six authored looks or the bare office: Boy Band **Amber arc, Rose fan, Velvet mist** and K-Pop **Prism cross, Relay blades, Neon tide**. Visible ceiling fixtures anchor sweeps and intersections; shallow pools and low translucent fog follow the calibrated foreground surface. Existing office illumination and actual desk/Worker depth remain. Most scheduled shows stay unlit.

Authored stories include a late arrival, wrong count with recognition and recovery, a true solo, Bell investigating or interrupting, a rare Bell join and an occasional Worker answer. Lark, Pip, Spool and service Spool retain distinct acting. Together/cascade entrances and exits supplement left/right/split travel and line/chevron/stagger formations. Solo and focal comedy use the open right aisle; incidental group actors can pass behind physical equipment.

`performance-variations.mjs` supplies seeded weighted choices, compatibility, rarity, admitted-performance gaps and elapsed cooldowns. `performance-effects.mjs` renders finite ceiling fixtures, beams, pools and wisps inside the existing performance owner. Actual audible media position and measured rhythm remain the timing source. There is no second music clock, perpetual render loop or work-state owner.

Accepted current work changes and single event cues cancel the stage; unchanged heartbeats do not restart it. Local writing cues wait for nib landing and preserve the hand/pen/page solution. Stop, Reset, mute, reduced/hidden presentation, context/source changes and disposal clear owned performance nodes without replay.

Studio adds 18 public recipes. **Ceiling lights and full stage** exposes fixtures and depth; the existing dancer/contact views retain their purpose. Full source-bound review, all 16 Worker/room contexts, real writing, natural recurrence, 11 lifecycle gates and matched performance measurements are documented.

[Theater research](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE2-EFFECTS-RESEARCH.md) · [score and scheduling design](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE2-PERFORMANCE-DESIGN.md) · [independent lighting/fog review](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-i-phase2/comedy-author/independent-effects-review.md) · [independent solo/writing review](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-i-phase2/worker-review/FINAL-MOTION-REVIEW.md) · [independent cascade review](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-i-phase2/qualification/root-cascade-review.md) · [source-priority evidence method](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/visualizer/prototype/evidence/polish-i-phase2/source-priority-method.md) · [final delivery](https://github.com/splatter85/Autonomous-Agent-Hackathon/blob/139b3531375fac29289482472dc4f83323268a5b/docs/campaigns/AGENT-VISUALIZER-POLISH-I/PHASE2-DELIVERY.md).
