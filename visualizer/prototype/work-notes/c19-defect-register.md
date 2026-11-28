# C19 consolidated defect register

Baseline: C18 delivery `3109503b2f7d385e04c04e1cd95ecc6acc926701`, runtime `8df30fd4bc0f9026de38c4f11eca343f0e066dfd`. Three native GPT-6.2 sol Ultra reviewers independently recorded findings before seeing other reviewers' conclusions. Root reconciled overlaps and source contracts before authorizing repairs. No confirmed P0 or P1 defect was found in the reviewed scope.

Independent reports: [visual](c19-review-visual.md), [runtime/UI](c19-review-runtime.md), [audio/DJ](c19-review-audio.md), [integration/contest](c19-review-integration.md). Baseline and repaired evidence are separate directories or filenames; nothing from C18 is relabeled as a C19 result.

## Prioritized findings and coordinated corrections

| ID | Priority | Confirmed defect and reproduction | Affected paths / bounded correction | Disposition |
| --- | --- | --- | --- | --- |
| C19-01 | P2 | At the same immutable source sequence, reverse a two-item ordered pending queue. The new order is accepted. | observations.js / observations.test.mjs: compare ordered queue entries and reject a contradictory cut atomically. | In repair — runtime |
| C19-02 | P2 | Supply activity phase completed with completed=[]; a row reads Completed despite no confirmed result. | work-list.js / work-list.test.mjs: qualify reported activity independently of completion facts and marks. | In repair — runtime |
| C19-03 | P2 | Trigger Demo Director near the end of split work; its old timer switches off newer review-note activity before dispatch. | app.js: bind role end callbacks to their owning occurrence as well as the cycle epoch. | In repair — runtime |
| C19-04 | P2 | Stop during the approval gesture; the canceled thumb pose remains frozen in the base pose. | app.js: clear decorative overlays before snapshotting Stop, preserving primary held-prop continuity. | In repair — runtime |
| C19-05 | P2 | Defer Sonny artwork decode, hide, finish decode, then return visible; the manual choice remains queued without a safe retry. | app.js: retain queued intent and retry on safe visible/resume boundaries; maintain manual precedence. | In repair — runtime |
| C19-06 | P2 | Plan a DJ handoff 35 ms before a valid 4-second trim end; the outgoing buffer leaks beyond the trim (Chrome peak 0.2363 versus zero control). | automatic-dj-core.mjs / automatic-dj.mjs / automatic-dj.test.mjs: preserve outgoing natural end automation and stop when look-ahead is late. | In repair — audio |
| C19-07 | P2 | Accept a working maintained fixture cut immediately after an idle hum starts; a decorative voice survives the next rendered working frame. | app.js with sound.js's existing cancelDecorative(): cancel idle/life/sound together on fresh-idle eligibility loss. | In repair — runtime; audio verifies |
| C19-08 | P2 | Sonny remains At rest throughout the scheduled head-support window because the canonical driver rejects a reachable native contact. | cast-rig.js / c18-idle.mjs: bounded cast-native decorative contact with interpolated entry/exit; ordinary work solver preserved. | In repair — visual |
| C19-09 | P2 | Atlas's hat seats on its upper face below the outer crown; some otherwise reachable native hat poses fall back because of canonical reach. | living-workshop.mjs / cast-rig.js: measure correct crowns, qualify the whole path, place only when supported; retain honest handheld fallback for unreachable casts. | In repair — visual |
| C19-10 | P2 | During Atlas reading, the page covers part of its only optic for about 1.5 seconds. | app.js: lower/move the Atlas-only reading target, retaining the same sheet grip and factual sequence. | In repair — runtime implements; visual validates |
| C19-11 | P3 | Select Atlas by keyboard; the hidden option leaves focus on BODY. | app.js: return focus to the picker disclosure before hiding the focused option. | In repair — runtime |
| C19-12 | P3 | Scroll an imported 111-row ledger page to the bottom, then Next; page 2 starts at the old bottom offset. | app.js: reset scroll on explicit page navigation while retaining expanded row keys. | In repair — runtime |
| C19-13 | P3 | Path-length tube travel and endpoint-linear stereo diverge by up to 0.104/0.139 normalized pan. | sound.js / sound.test.mjs with app.js travelRoute payload: schedule route vertices at cumulative-length fractions using the existing cue clock. | In repair — audio; runtime bridge |
| C19-14 | P3 | The component README still advertises two rooms and C16 as current. | visualizer/README.md, prototype/README.md, campaign README and CHECKPOINTS: correct current entry points and link the C19 checkpoint; preserve historical sections. | In repair — root |

The audio reviewer originally assigned C19-07 P3. Root classifies it P2 because the visible eligibility boundary and audio lifecycle disagree; its bounded correction is in scope either way. Early geometric estimates for C-3PO's crown used a target below the actual head top. Corrected native reach must be measured at the actual crown. This register does not require a worn hat if the supported anatomy cannot reach it.

## Exclusive production ownership and integration contracts

- Runtime: app.js, observations.js, work-list.js and their corresponding reducer/ledger tests. This lane also implements the small shared app bridges below.
- Audio: automatic-dj.mjs, automatic-dj-core.mjs, automatic-dj.test.mjs, sound.js and sound.test.mjs.
- Visual: cast-rig.js, c18-idle.mjs, living-workshop.mjs and directly related idle/living/cinematic tests. A narrow new native-contact helper/test is permitted if it avoids duplication.
- Root: package.json if test registration is needed, current documentation, consolidated evidence and all Git operations. Each reviewer owns uniquely prefixed QA and evidence paths.

The app adds travelRoute to its two intake cues and outgoing cue without changing occurrence identity or timing. It passes an optional resolveContact callback into decorative samplers. Only supported native rigs can supply that callback. Any ephemeral rightContact override must clear when absent, interpolate entry/exit, remain separate from primary work, and report the same actual grip used by prop layers. The fresh-idle true-to-false callback cancels visual and sound decoration before settling new source posture. Source facts and identity remain read-only throughout.

## Limitations and explicit dispositions

| Concern | Disposition |
| --- | --- |
| Complete below-desk anatomy, unrestricted 3D hand/finger motion and fully deforming paper | Existing fixed-camera/art constraints. Actual current sequences are inspected; no new blocking defect is inferred solely from missing hidden geometry. No rig or raster replacement without a concrete visible need. |
| Pixel or another cast cannot reach a correct crown through a believable path | Keep the supported handheld presentation and document it. A correctly refused unreachable pose is preferable to distorted limbs. |
| Human visual acceptance, music selection, realism/preference and listening fatigue | Remain owner decisions; automated graph measurements and rendered inspections do not close these gates. |
| C-3PO/Sonny names, recognizable art and supplied assets with undocumented redistribution/creation history | Unresolved rights/eligibility concern, detailed in integration review. Labels retained as requested; no permission or organizer clearance claimed. |
| Live ETHOS and whole-contest readiness | Outside C19. The reader remains disabled; fixture engineering does not establish real producer integration or contest unattended completion. |
| C20 and C21 | Not executed. C19 delivers the stable candidate; exhaustive frozen qualification and consolidated native filing remain separate. |
| Optional development presentation harness requires @napi-rs/canvas | Missing in this checkout. Ordinary unit suite and installed visible Chrome are used; no claim that the unavailable emulated harness passed. |

## Verification closeout

Pending coordinated repairs, full relevant unit/integration suite, targeted current-source Chrome regressions, non-author checks, representative rendered captures and the final runtime/evidence manifest. Each material defect is reproduced at baseline and verified against the repaired candidate; the final checkpoint will link exact receipts and commit hashes.
