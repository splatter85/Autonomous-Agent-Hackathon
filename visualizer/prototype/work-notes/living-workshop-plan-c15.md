# C15 — Living Workshop and automatic soundtrack research plan

Owner direction: Rick, November 27, 2026 (America/Chicago). Research and planning only. This adds AV18 and AV19 to the existing campaign; it does not implement features, close C14 defects, qualify a live producer, or reopen the completed sensory campaign. The application/artwork remain unchanged. C14 documentation was published at `9cda36fe26569ef7719231c6b1fc8e215469f17b`; the reviewed local C13 candidate remains `50cc3a8f281e06c958e81cd330944593d553f878`, separately preserved from published C12 implementation.

## Owner decisions that govern this plan

Work arriving while the Worker is occupied should visibly accumulate on the intake pile. Keep current capsule appearance; a new capsule color system is not selected. Increase emotional range for Pixel, Nexus and Atlas, especially readable surprise in faces/eyes, while Aureus remains the comparatively stoic gold robot. Consider an occasional thumbs-up, party hat retrieved from under the desk, paper noisemakers, restrained fireworks, and the fictional “desk pop” gag with a separate cosmetic counter. Make the office feel inhabited through occasional walking/rolling extras, coworkers leaning at a copier and sipping coffee, and a rare birthday scene with cake and a banner that is put up and later taken down.

The soundtrack is **automatic in the background, with a volume slider as its only runtime DJ control**. Rick selects calm, ramp-up and high-intensity music during setup. Track choice and transitions then run automatically. There is no runtime play/pause, Next, Hold, Stop, mode chooser, queue editor or transition-control panel. EUTONOS Music is a behavioral reference: **write an independent implementation from the detailed prompt; do not copy/port its code, reuse its player, or copy its assets/private music**. This supersedes the research team's earlier suggestion to embed/control the existing DJ and preserve its manual controls. The [implementation prompt](automatic-dj-implementation-prompt-c15.md) is the authoritative handoff for AV19.

The scene must remain calm enough to read. More work means a more focused Worker and more energetic selected music, while optional background activity decreases. Music, gestures and office fiction never create or alter actual work facts.

## Research team and evidence limits

The primary agent and three new native agents performed online research: `terra_emotion`, `terra_office`, and `terra_music`, each requested with the available native model `gpt-6.1-terra`. No external session or different model was substituted. The first focused on expressions, celebration, motion and accessibility; the second on ambient office scenes, truthful queue presentation and cleanup; the third on adaptive music, actual EUTONOS Music interfaces, playback lifecycle and the independent implementation prompt. The primary reconciled their proposals with Rick's final volume-only/no-code-copy instruction. Astra High additionally checked the installed native stage-creation schema read-only. This is separate from the two Astra Max / one Astra High C14 source review.

The ideas below are design proposals. Their timing/actor budgets are initial tuning values, not measured human-perception thresholds or claims about shipped behavior. No new artwork, audio, live interaction, party animation or DJ was created or played. Room calibration was consulted, but no new rear-room safe region or walking rig is qualified. EUTONOS Music source inspection established reference behavior, not deployed capability or permission to copy code.

## Two stages and their acceptance boundaries

| Stage / stable ID | Planned outcome | Dependencies and acceptance |
| --- | --- | --- |
| AV18 — `agent-visualizer-living-workshop` | Truthful intake stack; restrained character expressions and thumbs-up; bounded original celebration and background office scenes | C14 state/contact/lifecycle repairs; actual queue facets for live presentation; inspected room masks and supported rigs; independent interruption, accessibility and fatigue review |
| AV19 — `agent-visualizer-adaptive-music` | Independently written automatic DJ, owner-selected three energy groups, volume-only runtime UI, workload-sensitive music and bounded hurry acting | C14 clock/evidence repairs; truthful fresh queue/activity input; independent track/source setup and audio owner; browser/device and actual listening tests |

Append these labels after AV17 without renumbering AV0–AV17 or changing stable historical IDs. AV17 still means final regression and owner acceptance of the **chosen contest build**. Any AV18/AV19 feature admitted to that build must pass AV17 after integration; the numeric order is not permission to bypass final qualification. Both new stages remain planned. The deadline remains November 30, 2026 at noon CST (18:00 UTC). Repair source truth and timing, qualify actual ETHOS input and provide a simple judge launch before optional large celebrations or new full-body rigs.

## AV18: make the scene alive without making it busy

### 1. Intake pile is a projection of actual pending work

Use the producer's explicit intake/queue identities and dispositions from the [C14 architecture](ethos-architecture-c14.md). Do not calculate pending work as Received minus Completed: duplicates, revised work, reviews and independently observed delivery make that subtraction unreliable. Existing v1 observations do not establish all required arrival/admission/queue facets; implement the proposed versioned extension with the Builder rather than inventing a second reducer.

Distinguish an incoming submission from an admitted work order and from the item held by the Worker. The proposed main pile counts admitted, unassigned pending work orders; captured-but-not-admitted material can occupy a separately labeled printer/tray state if the producer supplies it. This prevents counting both an email and its derived work order as two jobs. If the Builder's authoritative queue semantics differ, resolve the mapping before animation.

| Actual fact | Scene result |
| --- | --- |
| New admitted order arrives while Worker is busy | Pending count and stable pile update immediately; Worker retains its current paper and task |
| Several orders arrive in a burst | Exact count updates for all accepted identities; coalesce travel animation without dropping facts |
| Worker admits/claims an order | That queue entry leaves the pile and becomes the held assignment, at the observed transition |
| Completion, review or dispatch occurs | Update those independent facets; do not dequeue a different pending order or infer delivery |
| Duplicate/revised submission | Follow producer identity/revision/coalescing evidence; update the correct entry instead of automatically adding paper |
| Queue unavailable, stale or outside this scope | Show unavailable or last-known pending state with freshness; do not display an empty live pile |

Start with a drawn stack capped around six to eight sheets and a readable exact pending count/overflow label. This cap bounds rendering, not data retention. A test should hold one active item, admit five more, revise one without adding an order, reject/coalesce one duplicate according to the contract, then claim the next item: the count must follow identities through every step. Source changes and reconnect must settle to the current consistent cut without replaying every historical arrival sound. Imported or demonstration data stays labeled and never becomes live through animation.

### 2. Character acting

Use distinct small beats rather than continuous exaggerated faces. Pixel can give a quick surprised double take, Nexus a measured raised-eye reaction, and Atlas an optic widening/shift supported by its actual aperture geometry. These are proposed mappings to inspect against the existing art, not assertions that every mouth/eye layer already exists. Keep their silhouettes and original raster assets. Aureus retains its face; a delayed glance, small nod or deliberately restrained thumbs-up supplies deadpan contrast if the rig supports it.

Useful acting beats include a glance toward a genuine intake arrival, a thoughtful pause during an observed consultation, a short surprise reaction to an actual exceptional state, and one acknowledgment after independently established completion. Emotions are artistic interpretation, not evidence of what an agent thinks. Do not infer success from a timer, director response or outbound capsule alone. A quick thumbs-up must wait for safe hand/pen ownership; finish a stroke or explicitly lift/set down the pen before a conflicting gesture. If the pose is unsupported, select another supported beat.

Live role flags clear when the actual role ends. A readable past-tense receipt/history entry can outlast the event, but an active flag cannot. This carries forward C14's reduced-motion defect and must be addressed before adding more reaction events.

### 3. Original celebrations, including the desk-pop joke

Retain all requested ideas in the stage backlog. Choose one flourish per eligible milestone instead of stacking every gag. A small completion usually gets only an expression or thumbs-up; a major verified milestone may earn the party hat, paper blower, slow decorative firework or fictional desk pop. A clearly labeled preview can exercise these without altering real metrics. Birthday scenes are ambient fiction, not assertions about an actual person's birthday or an ETHOS event.

The hat has an explicit under-desk pickup, supported reach, placement and return. A paper noisemaker unfurls and retracts. Fireworks use sparse, non-flashing arcs away from faces and status. The desk-pop scene is an original stylized comedic gun-in-air animation with original optional pop audio and a small **Desk pops** cosmetic counter. Do not use a film clip or copied movie sound. The counter increments once when that gag actually renders, never on replay/hydration, and remains separate from completed work or incidents. It has the same implementation and acceptance gates as the other planned gags; no separate permission ceremony is required by this plan.

Celebrations are optional presentation. Reduced motion substitutes a still or suppresses the decoration while preserving the actual result text. Existing sound-off choices continue to govern workshop effects. Noisy gags are rare, gain-limited and replace other flourish sounds rather than adding to an already busy mix. Actual human listening remains required.

### 4. Office vignettes with beginnings and endings

Generic background extras are cosmetic characters, not invented additional ETHOS workers. Keep them visually distinct from the real role/status presentation. Existing fixed-camera seated artwork does not prove walking legs; plan a simple original rolling extra or supported silhouette, then qualify any future walking rig. New extras, props and walking/rolling rigs are separately versioned future assets; preserve the original seated characters. Inspect both actual room plates, perspective, foreground masks and readable status regions before choosing routes or a copier position. Do not invent precise coordinates from a calibration file alone or regenerate existing art.

| Vignette | Proposed choreography | Bounded finish |
| --- | --- | --- |
| Passing colleague | One extra rolls/walks along a short valid rear route, pauses briefly, exits | Roughly 5–8 seconds, no continuous patrol |
| Copier coffee | Two extras lean quietly at a copier; one sips, then the other after a still pause | Roughly 15–25 seconds, only a few seconds of movement; leave or settle offstage |
| Birthday gathering | Three to five mostly stationary extras bring cake, erect a banner, hold a small party, lower/remove banner, remove cake and disperse | Roughly 30–45 seconds; one or two extras moving at once; rare session event |

Birthday is a finite state machine: prepare safe region → enter/place cake → erect banner → quiet celebration → take down banner → remove cake/exit → restore the original room region. Track ownership of every prop, actor, timer and sound. Every state has an idempotent cancellation path that removes only scene-owned temporary props/extras, restores any pre-existing copier/actors, and releases resources. If interrupted at banner placement, the next frame must not leave a floating banner or replay the party on reconnect. Skip the scene when the room cannot support it. A party hat left slightly askew or a delayed coffee sip can supply humor without more movement.

### 5. Shared attention and sound budget

Truth/status updates are immediate and outrank all decoration. Then prioritize foreground task acting, an eligible milestone celebration, and finally ambient office life. Start with one foreground reaction and at most one background vignette; normally only one of two background extras moves at a time. Birthday permits three to five still extras and at most two moving. Busy work can continue, but a new arrival or blocked state suppresses lower-priority decoration rather than queuing a catch-up show.

Initial tuning: wait 30–60 seconds of quiet before an ordinary office vignette, vary later opportunities across roughly 60–120 seconds, and leave at least 45 seconds of stillness after cleanup. Allow at most one medium foreground beat per 30 seconds globally; a major gag has at least a five-minute gap and one play per eligible milestone. Birthday is at most once per session, only after several minutes, and can be skipped. These are adjustable hypotheses, not commitments to a rigid timetable. Duplicated events never reset eligibility.

More robot sounds should add variety, not a higher average sound rate: alternate short original servo/chirp/rustle variants; suppress idle humming under music if it conflicts; cap simultaneous voices and skip low-priority sounds when occupied. Avoid a beeping alert for every incoming sheet. Critical truthful status remains readable without sound. Reuse the current effects system after its C14 repairs; do not create unrelated audio timers or assume remote music can be ducked through an unshared graph.

Honor system reduced motion and the app's presentation controls. Ambient pause/hide affects decoration, not actual ETHOS execution; a paused view must not masquerade as current live animation. Hidden/visible transitions drop missed decorative cues. A single accessible motion setting is preferable to a separate button for every joke. This is distinct from the DJ, whose only runtime control is volume. W3C's movement and audio criteria support these separate mechanisms [R3–R5].

## AV19: automatic soundtrack and workload pace

The [full implementation prompt](automatic-dj-implementation-prompt-c15.md) specifies an original module, three selected music groups, a single playback owner/audio clock, bounded compatible transitions, autonomous queue replenishment, repeat avoidance, stale-source handling, browser startup and a volume slider that automation can never raise. Requested energy, planned transition and actually rendered audio are separate states. A fresh browser can block audible autoplay; setup completion or a deliberate nonzero-volume interaction can request permission, with honest passive status if blocked [R6–R7]. No extra DJ transport controls are introduced to solve that browser constraint.

Pressure comes from fresh authoritative queue and active-work facts. Start with count-based thresholds qualified for the actual single-worker queue, or a meaningful producer-supplied capacity normalization; do not divide by invented capacity. Apply asymmetric persistence, smoothing and minimum dwell so one new sheet does not switch songs repeatedly. Calm music continues during verified idle. Unknown/disconnected/paused/stopped/unavailable are distinct from idle: drop pressure escalation, preserve a bounded neutral/last stable musical policy, and label source uncertainty without manufacturing work.

Worker hurry is bounded presentation: shorter optional hesitations, more focused gaze and a slightly quicker supported repeat gesture. It does not move actual completion earlier or make a stopped worker animate as busy. Begin near a 1.0–1.15 supported pace range, measure contact/audio behavior, and reduce the range if discontinuities occur. Change tempo only at an authored safe boundary or resample the composed pose/contact exactly. Do not multiply every global timer or restart a pen tween mid-stroke. Reduced motion keeps static truthful state. Under higher load, reduce background vignette opportunities and idle audio; do not make every robot, sound and prop accelerate together.

```mermaid
flowchart TD
  P["ETHOS producer: consistent cut"] --> V["Existing validation and reducer"]
  V --> F["Facts: queue, roles, work, freshness"]
  F --> W["Work list and intake pile"]
  F --> L["Smoothed workload policy"]
  L --> A["Bounded Worker acting"]
  L --> D["Original automatic DJ"]
  S["Owner music setup"] --> D
  U["Volume slider"] --> D
  D --> O["One playback owner and audio clock"]
  F --> B["Shared attention budget"]
  B --> N["Optional office scenes and gags"]
```

There are no arrows from music, acting or office fiction back to ETHOS or the reducer. Repository board status remains a separate source; it does not drive live intensity. Demo/replay input can exercise the system only with an explicit demonstration label.

## EUTONOS Music investigation and reuse decision

The full reference DJ is the separate `splatter85/EUTONOS-Music` repository, not the older EUTONOS dashboard's local-folder music helper. GitHub main was read at `34a31d2be7ddcc37fb7bf38bc18635be466007da`; a native checkout exists at `C:\Users\splat\OneDrive\Desktop\Apps\EUTONOS-Music`, HEAD `987de9adafc6e927764fb288b6a40c2a289ef543`, with an existing tracked work-board change. It was inspected read-only; no owner audio, including private rated tracks, was opened/copied. Neither source pin proves which assets are currently served.

At the pinned GitHub source, the existing DJ has revisioned intent/receipt/execution separation, a player-owned audio timeline and shared playback lock. Its `eutonos.music.embed.v1` monitor is read-only and its Mission Control embedding connects stopped. Per-setting human ownership, Hold and user-armed Auto Next are part of that reference product, not requirements to transplant into the workshop. There is no qualified three-energy workload bridge established by this research. Rick's final instruction makes such a bridge unnecessary for AV19: implement the desired automatic behavior independently, without attaching to or copying the existing application.

The pinned reference documentation also describes EQ-assisted mixing/bass handovers, filter and echo exits, tempo changes, bounded loudness matching, guarded loop extensions and a slowdown/brake exit. The independent prompt includes these as a sparse optional automatic tier, with media/metadata/headroom eligibility and a gentle fallback. These named behaviors are not a copied transition algorithm or a promise of identical audio. [S19 transition scope](https://github.com/splatter85/EUTONOS-Music/blob/34a31d2be7ddcc37fb7bf38bc18635be466007da/docs/S19_TRANSITIONS.md) explicitly separates engineering evidence from actual listening.

Reference documents: [S03 DJ](https://github.com/splatter85/EUTONOS-Music/blob/34a31d2be7ddcc37fb7bf38bc18635be466007da/docs/S03_DJ.md), [S12 Mission Control](https://github.com/splatter85/EUTONOS-Music/blob/34a31d2be7ddcc37fb7bf38bc18635be466007da/docs/S12_MISSION_CONTROL.md), and [Studio guide](https://github.com/splatter85/EUTONOS-Music/blob/34a31d2be7ddcc37fb7bf38bc18635be466007da/docs/STUDIO_APP.md). Read-only source evidence pins: `src/dj.ts` blob `dfdbdcedcd07e1e423a407b4a242f6797859c137`; `web/mc-monitor.ts` blob `892dd3dcfcc1435f623d33619f427afcc0f08d1c`; `web/studio.ts` blob `db2a1dd3bc701cde4ac123ea718063d37850c729`. These are provenance references, not code to include in an implementation prompt.

## KEEP / CHANGE / DEFER and repair sequence

| Decision | Scope |
| --- | --- |
| KEEP | Existing art, four character identities, Aureus's stoic face, current capsule appearance, separate work/review/dispatch/delivery facts, closed Animation lab, bounded quiet defaults |
| CHANGE in the plan | Add truthful pending pile and expressive/ambient possibilities; make music automatic with only volume at runtime; replace earlier embed/manual-control recommendation with independent implementation prompt |
| CHANGE before feature qualification | Resolve C14 evidence integrity, stale/contradictory input and capacity, audiovisual clocks, reduced-motion visibility and Stop/contact defects; qualify exact combined candidate |
| DEFER implementation | All new features until a bounded implementation assignment; bigger parties/fireworks/desk-pop and new full-body rigs follow small useful slices, with no promise of contest inclusion |

Execution sequence: (1) preserve/review the exact C13 recovery candidate and repair C14 findings; (2) obtain Builder's actual producer contract and traces; (3) implement queue projection and small supported expressions/thumbs-up; (4) independently implement/test the DJ with owner-selected local sources and volume-only UI; (5) couple only qualified workload facts to music and bounded pace; (6) add one office vignette, then rare complete celebrations if schedule permits; (7) run AV17 against the exact chosen build and actual judge launch. No role contracts, Hermes lifecycle, production accounts or Builder environment changes are authorized by this plan.

## Acceptance and Builder handoff

Builder must establish explicit arrival/order/queue/claim identities, revision and duplicate relationships, consistent cut/sequence, freshness/heartbeat, active/idle/paused/stopped/unavailable/unknown states, and read-only publication. The [AV16 handoff](builder-handoff-av16-c14.md) remains the detailed contract. A raw repository stage update, static file, historical trace or HTTP 200 is insufficient. The initial Builder check at `2026-11-28T04:06:05Z` found no qualified publisher or enrolled contest roles. A follow-up at `2026-11-28T04:41:57Z` records one newly reserved, natively verified persistent Worker with zero admissions/model calls; the other three roles and a maintained observation publisher remain missing. The new `runtime/ethos/role-routes.json` contains launch settings, not an activity feed. Prompt 1 remains blocked and there is no actual receiving/destination trace. This is a dated source/checkpoint readback, not a newly executed runtime test; later changes need another readback.

Qualification must cover concurrent arrivals while busy; pending pile saturation; exact duplicate/revision/claim sequences; stale/reconnected sources; immediate facts during cosmetic interruption; character/room switching; all event phases canceled; banner/cake/hat/extra cleanup; no repeated gag count on hydration; reduced motion and keyboard/screen-reader access; stable pen/grip and end-to-end sound timing at changed pace; bounded rendering/audio memory under bursts and a prolonged session. Use exact source manifests and the repaired C14 evidence tools, not event self-report alone.

For music, test browser permission denial, slider zero during transitions, missing files/groups, scope changes, ownership conflict, hidden/background operation, all three energy paths and actual listening at representative volumes. Separately record automated signal checks, observed rendered output, physical listening and owner preference. Judge setup must work without private music or a live producer: show honest unavailable/demo state and remain usable in silence. Provide a licensed/sample source option only if actually packaged and verified. No network music provider or portable file permission is presumed.

## Primary research references

- **R1:** [Apple Human Interface Guidelines — Motion](https://developer.apple.com/design/human-interface-guidelines/motion): purposeful optional motion; supports a quiet hierarchy, not the specific timing values proposed here.
- **R2:** [Microsoft — Animations and Transitions](https://learn.microsoft.com/en-us/windows/win32/uxguide/vis-animations) and [character animation principles](https://learn.microsoft.com/en-us/windows/win32/lwef/animation-principles): secondary, ignorable feedback; staging, timing and follow-through. These are historical design references, not current product requirements.
- **R3:** [W3C WCAG 2.2 — Pause, Stop, Hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide): conditional moving-content and separate auto-update requirements; a short individual vignette does not automatically exempt the whole page.
- **R4:** [W3C — Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions) (AAA) and [Three Flashes or Below Threshold](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold): suppress optional motion and avoid flashing effects.
- **R5:** [W3C — Audio Control](https://www.w3.org/WAI/WCAG22/Understanding/audio-control): independent volume control down to zero is an allowed mechanism; a DJ transport panel is not required by that criterion.
- **R6:** [Chrome autoplay policy](https://developer.chrome.com/blog/autoplay/) and [MDN autoplay guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Autoplay): audible playback may need a valid user gesture and actual success/error handling.
- **R7:** [Web Audio specification](https://www.w3.org/TR/webaudio-1.0/) and [MDN AudioParam](https://developer.mozilla.org/en-US/docs/Web/API/AudioParam): audio-clock scheduling and smooth gain automation; unsupported media/CORS still require explicit handling.
- **R8:** [Berklee — Scoring for Games](https://online.berklee.edu/takenote/scoring-for-games-top-techniques-for-composing-music-for-interactive-media/): horizontal resequencing and vertical layering are distinct adaptive techniques. Owner-selected full tracks favor resequencing; stems are not assumed.
- **R9:** [MDN Page Visibility](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API) and [prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/%40media/prefers-reduced-motion): observe host visibility/preferences and qualify actual lifecycle behavior.

Source-backed principles are separated from our creative inference and provisional budgets. The delivery receipt and native board own filing/publication status; this document records the design and next implementation boundaries.
