# Package E implementation contract — 2026-11-29

Owner-approved AV20 E1–E6, Windows Splatter only. Root owns Git, central integration, observations, controls, delivery coordination, release and native records. Explicit follow-up delegation assigns sound.js and receiving-sounds.test.mjs to equipment; presentation-shots.mjs and its test to couriers. Review evidence folders are disjoint under qualification. Three native GPT-6.2 Astra Ultra helpers are available and active.

## Ownership

- Equipment helper: receiving-equipment.mjs and receiving-equipment.test.mjs.
- Courier helper: receiving-couriers.mjs and receiving-couriers.test.mjs.
- Qualification helper: receiving-arrivals.test.mjs, qa/polish-e-qualification.mjs, evidence/polish-e/qualification.
- Root: remaining implementation and integration. No helper commits or writes outside its exact scope. Significant repairs receive non-author verification.

## Shared geometry

1536 × 865 registered scene. Preserve tube mouth (276,424), intake tray/Worker pickup (364,577), paper rotation −12°, outlet mouth (1134,480), paths and six physical status hitboxes. All equipment styles use one feeder leading-edge center (167,495), feed vector +X, back edge endpoint (162.5,483.5), near endpoint (171.5,506.5). Receipt sheet length 54, pinch 44 behind leading edge, roller travel 58. Courier stand x87, ground y541; body behind existing desk mask, reach/paper above equipment and beneath registered near feeder lip. No style-specific handoff shifts.

Equipment installs once, exposes paperLayer and feederClip, setStyles({machine,inbound,outlet}), setActivity({approach,hatch,feed,scan,outlet}), setReceived(count), reset and dispose. IDs: machines legacy/retro/industrial/smart; pipes independently legacy/classic/industrial/transit. Existing artwork retained. Original code-native SVG designs.

Courier renderer owns exactly one sheet through carry/contact/release; pure courierFrame and mountCourier.sample(progress) provide physical phase/beat/grip/feet/ownership evidence. Twelve variants: four couriers × normal/funny-a/funny-b. Host owns scheduling, cue/ack/camera eligibility, source identity and work counts. Only host's existing animation clock drives new presentation.

## Optional v2 receipt occurrence evidence

Existing v1/v2 publications remain accepted unchanged. Proposed optional v2 received event.capture is {source:'mailpit'|'desk-drop',receivedAt:'original UTC ISO string'}. Copy exact route and recorded time from authoritative producer capture evidence. Hermes source.json can be in inbox/{item}, originals/{item} or no-work/{item}; require number, folder and item match. Other entries must qualify their equivalent; the inspected Codex metadata.json lacks a persisted timestamp and cannot supply capture yet. Never derive route from ledger, assignment metadata, current clock or disposition. Preserve fractional seconds and +00:00 string. Mailpit Created and desk-drop ready-directory mtime are different producer timestamp origins; order by accepted sequence, never timestamp. Exclude source_id. Absent capture remains unknown/neutral. Producers must coordinate adoption for this pinned viewer; old strict consumers do not accept new capture fields.

A receipt presentation is eligible only for a newly accepted single contiguous received event, on a current named received-set baseline. Snapshots, prior members, same-cut/replayed events, backlog batches, gap, disconnect/reconnect and saved imports cannot animate arrivals. Arrival presentation never creates work, changes dispositions/counts or claims role activity. A bounded visual FIFO coalesces surplus presentation only; original work facts remain in the reducer. No-work and split-review truth stays separate from paper feeding.

## Pickup and integration

Planning HEAD 209e63fbbed8e6f86a84b002697a8c5020e38887; observed GitHub main e2e6111283b52a4a11ff9691445823747d830bde. Existing six generated documentation paths were marked dirty but had no content diff; preserve them through supported native views. C21 and A–D retained. Fresh baseline 213/213 tests on Splatter; native pickup screenshot and measurements in evidence/polish-e/qualification/pickup. Compare candidate to this immutable source with interleaved same-PC windows. Final source/current-main checks and pinned export/refresh are required. AV16 and owner visual/listening acceptance remain separate.
