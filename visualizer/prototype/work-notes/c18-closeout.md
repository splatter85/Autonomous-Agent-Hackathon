# C18 — consolidated implementation, verification and delivery

Date: November 28, 2026 (America/Chicago). Owner: Rick Kaplan. Scope: C18-I, C18-T and C18-C.

C18 implements all six requested packages from published C17. Consolidated engineering checks passed after the repairs below. This checkpoint and its evidence accompany the delivered runtime on main; the runtime source pin is distinct from the subsequent documentation/evidence commit. No C19 independent review, C20 full qualification, C21 native lifecycle filing or actual ETHOS connection was performed.

## Source and ownership

| Milestone | Commit |
| --- | --- |
| Verified C17 / GitHub main at pickup | 6433849b32484074039a9bc8571b69b413c9f991 |
| Ledger and provenance milestone | 1b2cd5c |
| Six-package implementation and shared application wiring | 60422e1 |
| Current-queue guard for writing pace | e404d909b0b358c4d14e14f07e0ff8ba538c72e0 |
| Final repaired runtime and focused tests | 8df30fd4bc0f9026de38c4f11eca343f0e066dfd |

The coordinator alone created the worktree, committed, integrated and published. Three native GPT-6.2 Astra XHigh helpers owned disjoint initial F1/F2/F3 assignments, then rotated into F4/A1/A2 and consolidated checks. The native spawn schema has no service-tier selector: explicit Priority routing was not verified.

Development worktree: C:/Users/splat/source/repos/autonomous-agent-hackathon-visualizer-c18-20261128. Integration worktree: C:/Users/splat/source/repos/autonomous-agent-hackathon-main-visualizer-20261127. The concurrent Builder checkout, historical evidence and original artwork were preserved. [Ownership and cue contract](c18-contract.md).

## Package outcomes

| Package | Delivered behavior | Main changed paths |
| --- | --- | --- |
| F1 — Environments | Original generated Orbit observatory and Glasshouse atelier; four rooms total. Three desk and three tube finishes select independently on unchanged contacts/routes. Registered plates, room lighting, prop and hand contact shadows. | environment.js; scene.js; scene-finishing.js; scene-calibration.json; assets/c18-environments |
| F2 — Idle/personality | Recline and fidgets; reachable cheek/shell support; physical pen pickup, three taps and return; spontaneous/alarm/bird wake events; selective thoughtful sounds. Existing working gaze retained. Safe shuffled cast rotation and verified-backlog writing pace up to 1.55×. | c18-idle.mjs; app.js |
| F3 — Ledger/names | Bounded scroll panel, one-line collapsed assignments, independent completion/review marks and expandable details. Optional item-scoped email, sender and assignment source; unknown and stale provenance stay qualified. C-3PO and Sonny are display labels; aureus/nexus IDs remain stable. | observations.js; work-list.js; appearance.js; c18-ledger.css; RUNTIME_INTERFACE.md |
| F4 — Living Workshop | Circular expandable headshots; queued manual selection disables automatic rotation. Original finger art supports approval gestures; hats, poppers, blowers, three-burst fireworks and fictional desk-pop count. Walking/rolling colleagues, coffee and birthday setup/teardown. Blended expression/gaze transitions; stoic C-3PO retained. | living-workshop.mjs; cinematic-rig.js; cast-rig.js; app.js; c18-controls.css |
| A1 — Sound | Original synthesis for transport, machinery, paper, pen, movement, thoughts, celebration and wake cues. Stable occurrence IDs, spatial cues, optional-cue spacing and selective interruption. Existing mute/gain/reduced-motion lifecycle and quieter Continuity preserved. | sound.js |
| A2 — Automatic DJ | Separate owner-file setup for Calm/Ramp/High; bounded atomic local storage and deduplication. Workload-driven selection, conservative measured pulse transitions, smooth fades, original single-tab owner/cleanup engine, volume-only normal UI. Storage-denial fallback preserves the existing served configuration. | automatic-dj.mjs; automatic-dj-core.mjs; c18-dj-library.mjs; c18-dj-prepare.mjs; c18-dj-setup.mjs; music-setup.html |

Shared index.html, package.json and README.md were updated. Focused tests are included in the ordinary npm test command. No EUTONOS Music implementation or private music was copied. The shipped music collections remain empty.

Package details: [F1](c18-f1.md), [F2](c18-f2.md), [F3](c18-f3.md), [F4](c18-f4.md), [A1](c18-a1.md), [A2](c18-a2.md). [Complete changed-path inventory](../evidence/c18-combined/changed-paths.txt). The [delivery audit](../evidence/c18-combined/delivery-audit.json) confirms the checked documentation links resolve, all 63 pinned hashes match, and original artwork is unchanged.

## Consolidated verification

The [evidence directory](../evidence/c18-combined/) preserves initial attempts and repaired results. Automated browser runs used installed Chrome 158.0.8127.37 on Splatter, visible and isolated, with physical output muted. Foreground-sensitive checks were serialized. No personal Chrome session was used.

| Check | Result and limit |
| --- | --- |
| Final focused unit/integration suite | 126/126 passed on committed runtime 8df30fd. Sixty-three runtime, test, configuration and C18 asset hashes stayed unchanged during the check. [Log](../evidence/c18-combined/unit-final.log), [manifest](../evidence/c18-combined/runtime-manifest.json). |
| Combined Workshop | 45 checks passed, 33 rendered captures, four complete cycles: dispatch, local completion, direct review and split result/review. Counts, held-prop release, manual queueing, automatic rotation, backlog speed, reduced motion, Stop, saved cuts, layout and disposal passed; no page or resource errors. [Results](../evidence/c18-combined/workshop-r3/results.json). |
| Rendered motion | Actual 21.64-second VP8 recording contains 541 compositor frames at 1440×1060. Sampled sequences show all four robots moving and handling props. The controlled presentation clock does not establish normal-time cadence. [Video contact sheet](../evidence/c18-combined/workshop-r3/video-contact.jpg). |
| F1/F4 | Four representative room/material combinations plus eight robot/new-room views; three revised native salutes, fireworks, two passer movements, hat/popper/blower, coffee and birthday setup/teardown. Actual captures were inspected. Final party-prop visibility recheck had no page/HTTP errors. [Initial](../evidence/c18-combined/environment-life/receipt.json), [refined](../evidence/c18-combined/environment-life-refined/receipt.json), [final party props](../evidence/c18-combined/environment-life-party-props/receipt.json). |
| Idle and audio | Final exposed-mat tap target measured three right-hand-owned, nonduplicated contacts within 0.099 SVG scene units and maximum 1.6 ms scheduler offset. Captured graph peak approximately 0.0738. Optional crowding, selective cancellation, Stop, reduced motion, fresh/stale fixture and reviewing-state boundaries passed. This is graph/scheduler evidence, not speaker latency or listening approval. [Final tap receipt](../evidence/c18-combined/audio-idle/exposed-mat/receipt.json). |
| Ledger and owner music setup | 64-item fixture used a 288 px panel with 1,884 px scroll extent at desktop/mobile widths. Keyboard expansion, paging retention and explicit provenance passed. Two generated WAVs populated three collections; invalid replacement preserved the old selection. Measured 120/122.009 BPM produced a beat/EQ transition at rate 0.983536; volume zero released ownership. [Receipt](../evidence/c18-combined/ledger-dj/receipt.json). |
| Maintained workload fixture | Current evidenced backlog raised replay music energy; unchanged responses expired at their original time; stale facts returned to calm; a newer idle cut recovered. No actual ETHOS source was attached. [Receipt](../evidence/c18-combined/dj-maintained/receipt.json). |
| Storage fallback repair | The added focused DJ regression passes when IndexedDB access is denied, while malformed local manifests remain errors. This repair is included in the final 126 tests; earlier browser receipts retain their earlier source hashes. |

C18-T found and repaired visually curled salutes, faint fireworks, a blower aligned with the window sill, sparse popper ribbons, an alarm gaze pointing away from the clock, a pen tapping over the retained local result, and optional browser storage incorrectly suppressing static music configuration. The first two combined harness attempts failed because its waits used the overridden animation clock and a select lived inside the closed lab; the corrected third attempt passed. Those failures remain in their original directories.

The final runtime manifest pins the integrated source. Earlier browser receipts intentionally describe their actual earlier source; changed behaviors have affected reruns and final unit coverage. None is relabeled as a full frozen-source C20 qualification.

## Visible preview and music use

The dedicated owner preview is at [http://127.0.0.1:55818/prototype/](http://127.0.0.1:55818/prototype/) on Splatter, using the isolated C18 worktree and its own Chrome profile. Sound starts off and music starts at zero. A final real-time demonstration cycle and visible-window readback are retained in [the preview receipt](../evidence/c18-combined/preview-delivery.json) and [screenshot](../evidence/c18-combined/preview-delivery.jpg).

Open Animation lab → Sound & behavior → Choose calm, ramp and high-energy music. Save owner-selected files, then reload the Workshop at the same origin and profile. Adjusting Music volume is the normal playback control and can satisfy the browser's first-gesture requirement. The local loopback server is a preview, not a deployed service or an ETHOS connection.

## Remaining limits and next boundary

- Human visual acceptance, owner music selection/preference and listening fatigue remain open. Generated signal tests do not establish musical taste.
- Sonny's chin target is outside the present registered arm reach; that pose falls back to seated idle. Hats use hand-held presentation when a crown cannot be reached. C-3PO keeps restrained acting.
- The new model supports 36 room/desk/tube combinations. Focused representative combinations were checked; exhaustive coverage was not attempted.
- Faster working was visibly exercised against a verified authored demonstration queue. The existing observed-work posture remains settled; current observed idle and the music evidence projection are fixture-qualified. No actual producer choreography is claimed.
- Residual finger articulation, seated anatomy, extreme reach and projected paper deformation from C17 remain for C19 unless a new blocking defect appears. C17 native filing and comprehensive final administration remain for C21.
- C19 is the next separately authorized stage. C20 and C21 were not started.

## Naming and submission concern

The requested C-3PO and Sonny labels are retained. The [official Agentware brief](https://agentwarehack.com/brief/) requires public OSI-licensed delivery and code authored during the contest window, but the inspected brief supplies no explicit clearance for these recognizable names or depictions. [StarWars.com](https://www.starwars.com/databank/c-3po) identifies C-3PO; [Disney's D23](https://d23.com/ultimatefanevent2026/disneylegends/alantudyk/) identifies Sonny from I, Robot. The [U.S. Copyright Office](https://www.copyright.gov/help/faq/faq-protect.html) distinguishes names from possible trademark protection. These sources do not establish rights to distribute recognizable character artwork. The concern is reported for submission review; no alternative names were silently substituted and no organizer permission is claimed.
