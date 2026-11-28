# C14 — independent source review and repair decisions

Review date: **November 27, 2026 (America/Chicago)**. This is a review and integration-planning checkpoint. No application correction or ETHOS connection is implemented by C14.

## Decision and source boundary

**Keep the existing application and artwork. Make targeted reliability repairs before live integration or a new qualification claim.** The review confirms seven P2 defects and two P3 defects, plus one optional P3 clarity improvement. No P0/P1 defect or confirmed data exfiltration was established in this bounded review. This is not a general security certification.

| Source | Exact revision / observed state | What it establishes |
| --- | --- | --- |
| Published C12 main and visualizer branch at pickup | `761530fd41851874e441945b90fea1f652d5db53` | Existing published implementation and historical qualification. |
| Preserved local C13 repair | `995719cfe09b1305749417ad0a1a4572ff836fe9` | Eight earlier repairs and a partial, failing browser attempt. |
| Primary source reviewed here | `50cc3a8f281e06c958e81cd330944593d553f878` | Local C13 follow-up, two commits ahead of GitHub, with additional dirty documentation/NAV/evidence. Core reviewed file blobs were matched to native Git. |
| Concurrent Builder checkout | `33d26c30cc5ad67440f2b42b6859ff0842ff2cdd`, branch `local/eutonos-contest-setup` | Untracked staged implementation and Builder-recorded isolated spool smoke inspected read-only, separately hashed in the architecture report. No qualified producer. |
| C14 delivery branch | `work/agent-visualizer-review-c14-20261127`, based on published C12 | Documentation and native records only. It deliberately does not merge or overwrite the local C13 code or owner changes. |

All line references below are repository-relative **at C13 `50cc3a8`**, unless explicitly labeled C12. Current published C12 files may have different line numbers. Resolve references using that revision in the preserved local repository; an unpublished commit is not a promised GitHub URL. The [C13 recovery record](recovered-c13-review-c14.md) records prior work before any new implementation.

## Actual independent assignments

| Reviewer | Native requested model and reasoning | Responsibility |
| --- | --- | --- |
| Primary | Current native coordinator | Application state, observation reducer, imported data, work history, security, UI, source verification, consolidation and repository delivery. |
| `/root/audio_review` | `gpt-6.2-astra`, `max` | Sound, audiovisual clocks, lifecycle/cleanup, performance, browser limits and evidence validity. |
| `/root/animation_review` | `gpt-6.2-astra`, `max` | Animation, gaze/personality, grip and pen/paper contact, reduced motion, cinematic regressions; then independent observation checks. |
| `/root/ethos_architecture` | `gpt-6.2-astra`, `high` | Actual Builder interfaces, ETHOS/Hermes evidence, producer contract, repository separation and NAV integration guidance. |

Native spawning was available with these explicit configurations. No model substitution or external agent session was used. Helpers received bounded review assignments, then reproduction/architecture and document-review follow-ups. Configuration is an observed tool setting, not an independent claim about provider internals.

## Confirmed findings

Severity: P2 requires correction before the affected import, accessibility, synchronization or qualification claim is relied on; P3 is a localized correctness defect. KEEP preserves qualified behavior, CHANGE proposes a correction, and DEFER names an unresolved dependency or lower-priority improvement. **All product and test-code CHANGE items below are proposed, not applied.**

### F01 · P2 · CHANGE — delayed contradictions bypass the snapshot watermark

**Location:** `visualizer/prototype/observations.js:138,144–150,239–251,258–262`; inclusive-cut contract in `visualizer/prototype/RUNTIME_INTERFACE.md:23–26`.

**Reproduce:** import a fixed-scope snapshot at sequence 10 with `reviews: ['slip']`, a Director-active event at 11, then `review.closed('slip')` at 10. The importer accepts it, shows cursor 11, current review count 1 and “Needs review.” Put the closure immediately after the snapshot and it rejects the contradiction. A disagreeing second full-review snapshot at 10 is likewise ignored after the unrelated event at 11.

**Impact:** the same explicit contradictory evidence is accepted or rejected depending on arrival order. A current amber indicator can survive an internally inconsistent import. Advancing displayed facet freshness on an unrelated event must not erase the evidence needed to validate an earlier inclusive cut.

**Correction:** validate claims at their source watermarks independently of the displayed cursor. For bounded saved imports, prevalidate all supplied claims before committing the view. For a maintained consumer, specify a retained validation witness or replay floor plus a covering snapshot; never silently discard contradictory source evidence. Preserve work/review namespaces and quiet historical replay.

**Regression:** both arrival orders; conflicting old-cut snapshots; a historical closure agreeing with an empty snapshot; unrelated role/activity events; omitted facets; a gap followed by a covering cut. Contradiction rejects the entire import and leaves the previous UI unchanged.

### F02 · P2 · CHANGE — valid imported data has no practical capacity bound

**Location:** `visualizer/prototype/app.js:88–119,357–360`; `visualizer/prototype/work-list.js:75–131`.

**Reproduce:** create a version-1 snapshot with 100,000 short received IDs and empty completed/review sets. The verified fixture is 889,068 UTF-8 bytes, below the upload control's 2,000,000-byte cap. It imports and projects 100,000 rows. Import plus projection took 416 ms in the disposable Linux Node fixture. Paste also lacks the upload byte check. The render path synchronously creates or updates every projected row.

**Impact:** ordinary valid data can monopolize the UI through parsing, state work and DOM fan-out. This is a confirmed missing bound and reachable large projection; no real-browser hang or crash was induced. It is not an HTML-injection finding.

**Correction:** use common byte, packet and identity admission limits for file, paste and future transport; reject unsupported sizes atomically with a useful error. Bound or page rendered rows while retaining the authoritative cumulative facts. Do not silently truncate the v1 source set and report a false count.

**Regression:** the largest supported input stays responsive; one over each limit fails before mutation; UTF-8 and paste/file boundaries agree; visible row count is bounded; expansion and totals remain correct across pages. Include a prolonged-source capacity policy in AV16.

### F03 · P2 · CHANGE — low frame rate separates travelling sound from the capsule

**Location:** `visualizer/prototype/app.js:155–165,299,321`; `visualizer/prototype/sound.js:5,268–276`. Also present in C12 (`app.js:157,286`; `sound.js:198`).

**Reproduce:** drive the real Play listener and production rig/synth through the existing deterministic DOM/RAF adapter. At 16.67 ms callbacks, the intake travels for 1,700.34 ms while its PCM lasts 1,630 ms. At 100 ms callbacks it travels for 2,900 ms, remaining in motion for **1,270 ms after the sound ends**. These are controlled application/audio-clock measurements, not physical speaker measurements.

**Impact:** `tween` caps visible elapsed progress at 60 ms per callback while the audio buffer and pan use the audio clock. A coincident starting frame does not establish continued synchronization during a slow foreground run.

**Correction:** give the transport and sound a compatible elapsed-time basis, excluding explicit pauses and hidden intervals. Choose bounded visual catch-up or another deliberate presentation policy; preserve interruption cleanup and one factual intake. Apply the policy to outbound transit too.

**Regression:** compare onset, midpoint, arrival and phase completion at 16.67 and 100 ms, and irregular foreground stalls. Test Pause, hidden/visible and appearance changes; no hidden catch-up or duplicate cue. Retain actual-browser inspection for the selected policy.

### F04 · P2 · CHANGE — the browser qualifier and captured clip do not enforce 80 ms

**Location:** `visualizer/prototype/qa/av15-coverage.js:35–65,96`; `qa/av15-probe.js:129`; `qa/av15-browser.mjs:125,161`; `qa/av15-audit.mjs:8`; `package.json:1` (all under `visualizer/prototype/`).

**Reproduce:** change one genuine C13 receipt's visible timestamp to put it 81 ms before its cue and recompute the signed delta. The coverage routine used by the browser run returns no finding. The separate matrix-directory audit flags the outlier, but does not read the captured clip. Running both documented commands therefore does not close a clip-only timing failure.

**Impact:** a green browser command or recording is weaker than its timing claim.

**Correction:** share the numeric timing gate between per-case, aggregate and recording paths; propagate failures to the relevant command exit and retain explicit pair counts.

**Regression:** ±81 ms fail for matrix and captured clip; ±80 ms pass; missing/nonfinite values still fail. Check both return data and process exit status.

### F05 · P2 · CHANGE — qualification trusts mixed generations and absent trace evidence

**Location:** `visualizer/prototype/qa/av15-coverage.js:22,56,68–96`; `qa/av15-browser.mjs:105,121`; `av15-coverage.test.mjs:68`.

**Reproduce:** the C13 auditor accepts 63 genuine C12 receipts plus one genuine C13 receipt as a complete 64-case/408-pair passing matrix. Corrupt eleven ink identities in the C13 clip: version 2 detects eleven identity errors, but omitting its self-declared timing version removes those errors (the independent missing stroke still fails). Delete all 42 sound trace entries from a real reduced-dispatch receipt: aggregate audit remains green.

**Impact:** old files, a schema downgrade or an inactive trace recorder can stand in for a new candidate's qualification. Correct silence requires positive evidence that the intended cues were suppressed while the graph/recorder was actually participating.

**Correction:** pin expected source, run identity, timing schema and required configuration in a trusted run manifest; bind every receipt to it. Make legacy replay explicit. Require ready/enable evidence and expected suppressed cue identities for quiet cases.

**Regression:** mixed source/run, absent or unsupported schema, corrupt stroke ID and an emptied reduced trace fail. The genuine C12 archive remains reproducible only in explicitly selected historical mode. Do not retrofit old receipts as current-source evidence.

### F06 · P2 · CHANGE — a bare audit command rewrites archived evidence

**Location:** `visualizer/prototype/qa/av15-audit.mjs:6,13`; C12 `visualizer/prototype/package.json:1` also routes its shortcut to the archive.

**Reproduce:** in a disposable complete copy, run `node qa/av15-audit.mjs` without arguments. It exits 0 and rewrites `evidence/av15/cue-audit.json`, changing SHA-256 from `69b98becd63cef7940d094d25601ff35b1ba7512af5656006f7d117c91e1cd07` to `9c744a9e75e853cb2fc876bcd7692db437adfca4f46aded6b7575eb7d564b153`. Original repository evidence was not touched by this review.

**Impact:** verification itself changes an immutable historical receipt and breaks its manifest relationship. C13's fresh browser-run directory does not repair this separate auditor default.

**Correction:** make archive verification read-only by default, or require an explicit distinct output destination. Reject an archive collision. A bare invocation may print usage without writing.

**Regression:** archived hashes stay identical after verification; a fresh derived report can be written to a new path; colliding destinations fail without mutation.

### F07 · P2 · CHANGE — reduced motion makes a role event nearly unreadable

**Location:** `visualizer/prototype/app.js:155–166,304–305,447–451`.

**Reproduce:** a direct-review sample in the production listener fixture shows the Director active for one refresh: 16.67 ms at 60 Hz, 8.33 ms at 120 Hz. The sample completes in twelve fixture ticks. A reduced local cycle has nine right-grip jumps over 40 scene pixels, maximum 175; the normal 60 Hz cycle has none and a 7.45-pixel maximum. Final review facts survive.

**Impact:** one shortcut applies to both physical interpolation and intentional dwell. A user cannot reliably read the transient role sign; pose changes depend on refresh cadence. The collapsed Sample event history already retains the role on/off sequence (`app.js:132–135`, `index.html:103`); that retained history does not make the transient sign readable. This establishes readability/transition behavior, not a medical flashing threshold or an individual discomfort claim.

**Correction:** separate settled reduced-motion poses from readable event/status history. Reuse or surface the existing past-tense sample receipt, or give the authored demonstration intentional dwell. A completed role event may remain visible as history; do not hold a real role's active flag true after the producer says it stopped. Preserve final facts and decorative silence.

**Regression:** readable role history at 60/120 Hz; bounded settled poses; keyboard interaction; hot preference changes; correct final facts and actual live role stop semantics.

### F08 · P3 · CHANGE — reduced-motion writing drops the first stroke of each row

**Location:** `visualizer/prototype/app.js:163–164,201–212`; `scene.js:277–284`; coverage gaps in `qa/choreography-check.mjs:251–278` and `qa/av15-probe.js:103–105`.

**Reproduce:** Pixel local completion produces twelve nonzero SVG stroke identities in normal motion and nine in reduced mode. Missing IDs are `nib-0-0-0`, `nib-0-1-0`, `nib-0-2-0`; approximately seven pixels disappear at each row's beginning. The first callback seeds a move at its endpoint instead of drawing the first segment.

**Impact:** reduced motion changes the settled sheet. C13's normal-motion twelve-stroke regression and coarse reduced ink-change assertion miss it.

**Correction:** seed the landed nib origin before drawing the first endpoint. **Regression:** twelve identified, nontrivial segments and equivalent settled endpoints in both modes, including a preference change during approach. Retain reduced decorative silence.

### F09 · P3 · CHANGE — Stop nudges an adjusted lifted pen before freezing

**Location:** `visualizer/prototype/app.js:39–40,61–65,154`; existing coverage in `qa/choreography-check.mjs:236–241` and `qa/playback-boundaries.mjs:55–86`.

**Reproduce:** Stop with a lifted owned pen at −6.3104° cosmetic adjustment. Total rotation immediately changes from 124.6896° to 131°, moving the nib 2.8621 scene pixels, although the UI promises held objects stay in place.

**Impact:** sensory cleanup removes part of the composed pose before the stopped pose is preserved. The fixed paused-cast case does not cover this boundary.

**Correction:** freeze the composed held transform before clearing sensory state. **Regression:** before-click, immediate-after and later-frame transforms match for a nonzero lifted pen; include Pause→Stop and subsequent manual wrist input.

## Optional improvement and risks

| ID / decision | Evidence and impact | Recommendation / regression |
| --- | --- | --- |
| O01 · P3 optional · DEFER — collapsed-row priority | `work-list.js:94–111`, `app.js:110–115`: completion known at seq10, current activity at seq11 (“Working,” “Waiting for approval,” or “Stopped by owner”), completed facet omitted. Collapsed row prioritizes “Completed (last known)”; expanded/global status is correct. This is summary priority, not fabricated completion. | Show current item activity beside the separately fresh/stale historical completion check. Test current rework/wait, stale activity, confirmed completion and separate queue/review IDs. |
| R01 · CHANGE before indefinite live use | `observations.js:229,266–268` clones retained state; views scan it. A disposable 1,000/2,000/4,000-event sweep took about 412/1,473/6,004 ms total; the next 100 events averaged 0.74/1.42/2.83 ms each. No live producer incident was measured. | Define capacity, replay floor and snapshot compaction without silently truncating cumulative truth. Prefer complete supported snapshots for MVP. Profile at the agreed capacity. |
| R02 · CHANGE the contact oracle before claiming independent geometric precision | `app.js:61–65` and `qa/av15-probe.js:43–50` / `qa/choreography-check.mjs:133–143` share the declared grip model. An injected 20-pixel layer translation passes model/ancestry checks while the actual composed transform differs by 20 pixels. Unmodified baseline measured zero. No shipped slippage demonstrated. | Compare independent finger/prop landmarks through actual browser CTMs; keep displaced negative control. The historical `1.6078e-13` result measures numerical model consistency, with images as separate corroboration. |
| R03 · DEFER until real profiling | `app.js:459–479`, `pixel-rig.js:205–248`, `cast-rig.js:213–254`: thirty idle fixture ticks generated 780 Pixel / 1,170 Atlas identical SVG attribute writes; initial/reduced idle generated zero. | Profile one actual foreground tab before optimizing. These counts do not establish FPS, battery use or a performance regression. |
| R04 · DEFER qualification to the selected supported environment | The reviewed AV15 matrix and C13 attempts used Windows Chrome; the prototype also documents a separate historical C7 cloud preview. No new C13 compositor matrix, physical audio latency or cross-engine qualification was established here. | Declare the judge browser; run bounded capability/error checks there. Test another engine if it becomes supported. Human headphone/speaker listening and fatigue are separate AV11/AV15 gates. |
| R05 · CHANGE as part of live embedding | Sound cleanup is good within the standalone page, but an indefinitely mounted feed needs cancellation, unsubscription, graph/capture teardown and deduplication retention policy. | Exercise mount/unmount, stopped publisher, interrupted enable, failed/retried context and repeat reconnect with one subscriber and no replay cues. Do not call an unmeasured standalone page lifetime a proven leak. |

## KEEP decisions and security coverage

Keep original artwork, registered scene geometry, seeded bounded personality, independent clipped optics including Atlas's moving optic, fixed-camera rig, single held-prop ownership and the quiet Animation lab. Keep source badges, unknown/stale presentation, distinct work/review/transfer IDs and independently evidenced completion, dispatch and delivery. An arrival while the Worker is busy remains separate pending work, not a new Worker assignment.

Keep strict imported shapes and sanitized identifiers, `Map` identity stores, text-content rendering, gesture-only audio enable, failed-graph cleanup, consumed-cue suppression and quiet saved reconciliation. Eight targeted malformed/markup/path/sequence/prototype cases rejected atomically without altering the prior accepted state. Eighty reverse historical replay traces (3,240 events) preserved factual rows and emitted no cues. A gapped future completion stayed unavailable until a covering snapshot; identical text across work and review namespaces stayed separate. These checks support the named boundaries, not all possible hostile inputs.

Source review covered visibility, pause/resume, Stop, appearance request generations and failed-asset recovery. The recovered C13 work addresses earlier failures in these areas. Material source changes must still receive fresh candidate qualification; passing focused fixtures alone does not promote them to the published C12 baseline.

## What the evidence actually proves

The historical C12 qualification used production candidate `bc664735e0617cd958cca44c563e0edf0537ecf7`; its recorded 62 focused tests and eight browser edge groups belong to that historical qualification. The C12 matrix was independently recalculated: **64 cases, 19,172 sampled frames, 408 timing comparisons, maximum 44.0 ms**. The pairs comprise 288 nib, 32 intake, 32 printer, 24 pen, 16 roll and 16 outlet comparisons. The reduced half has no timing pairs; it records 1,000 suppressed cues and sixteen played role signals. Normal capture cadence was roughly 23.1–23.5 callbacks/second, not a frame-rate certification. The original nib method matched a cue to the nearest family ink change. Physical output latency, sustained transit synchronization and human preference do not follow from these numbers.

The recovered first C13 attempt has 24 cases, 128 pairs, eight first-stroke findings and forty missing configurations; its clip also failed a stroke. Its late-device failure/retry edge passed. The follow-up source records 74 passing native tests and controlled cadence checks, but the promised final `evidence/c13-review-repairs/README.md` is absent from the inspected worktree. It is not accepted as qualified.

This review independently ran **38 state/history/preview tests** and **17 sound/audit tests**, all passing, plus the disposable reproductions above. These targeted tests expose blind spots despite existing suite success. No completed sensory campaign was repeated, original evidence rewritten, live runtime driven, mail sent or owner account changed. Machine-readable measured results are in [review-evidence-c14.json](review-evidence-c14.json); portable recipes are in [review-reproductions-c14.md](review-reproductions-c14.md).

## Proposed repair and qualification sequence

Read and pin the preserved C13 commits and dirty receipts before starting any correction. Then:

1. **Protect evidence first:** F04–F06. Make the verifier read-only for archives, enforce source/run/schema identity and timing limits, and add negative controls. This prevents later green receipts from hiding missing coverage.
2. **Repair factual input:** F01–F02 and R01. Reject contradictory cuts atomically, define practical admission/replay limits and bound displayed rows. Independently re-review the reducer before connecting a live feed.
3. **Repair presentation boundaries:** F03, F07–F09 and R02. Align transport clocks, make reduced presentation readable with correct settled ink, preserve the stopped pen and establish independent contact measurement. Keep art and interfaces.
4. **Reconcile the preserved C13 candidate:** apply authorized fixes in an isolated branch after reading its two commits and dirty receipts; qualify the exact combined source. Preserve failed attempts and generate a fresh, manifest-bound browser matrix and clip. Do not replay a stale archive as qualification.
5. **Implement AV16 only after Builder handoff:** follow the [architecture](ethos-architecture-c14.md) and [Builder contract](builder-handoff-av16-c14.md). Add an event-driven live presenter, not a call into timed demonstration choreography. Qualify genuine source traces and failure recovery independently from repository status.
6. **Close human and submission gates:** actual sound/fatigue audition, integrated AV17 regression, judge launch from ordinary setup, and Rick's acceptance. Defer new artwork, broad render refactors and optional styling.

The next implementation assignment should authorize this bounded repair sequence and candidate qualification. C14 itself authorizes and delivers review/planning documentation and native/Git integration only. AV11/AV15 remain active for listening; AV12–AV14 retain historical scoped completion; AV16 remains blocked on the actual producer contract; AV17 remains planned. See the [closeout receipt](integration-closeout-c14.md) for observed filing and publication, not inferred delivery.
