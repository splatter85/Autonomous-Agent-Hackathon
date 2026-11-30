# Package I Phase 1 handoff

Phase 1 implements I1-I3: research, music and choreography infrastructure, six original group routines, seated Worker participation, and independent rendered qualification. Theatrical effects and the comedy library remain Phase 2.

Runtime checkpoint: `948195764233bf4d30d7c94d2b80d145c1bb07e8`. It includes Package H runtime `4695b2e6895744a0e9a5e158784699aaacc813b8`. Final integration, publication, preview and native filing are recorded in [DELIVERY.md](DELIVERY.md); a source commit alone does not establish those outcomes.

## Start here

- [Campaign scope and native stage IDs](README.md)
- [Primary dance research, movement vocabulary and original scores](RESEARCH.md)
- [Independent continuous-motion qualification](../../../visualizer/prototype/evidence/polish-i/qualification/README.md)
- [Independent seated Worker review](../../../visualizer/prototype/evidence/polish-i/worker-review/README.md)
- [Independent audio review](../../../visualizer/prototype/evidence/polish-i/audio-independent-review.md)
- [Canonical immutable exporter](../../../visualizer/RUNTIME_DISTRIBUTION.md)

The final delivery page identifies the exact standalone preview. In its Animation Test Studio, choose **Music performance**. These rehearsals use an explicitly synthetic 120 BPM clock through the same production engine. The ordinary viewer uses actual locally configured audio. Boy Band and K-Pop folders are separate entertainment categories; Idle, Work ramping up, Working hard and Country retain their existing roles.

## Reusable architecture

| Owner | Responsibility and extension seam |
| --- | --- |
| `prototype/music-tags.mjs`, `c18-dj-library.mjs`, `c18-dj-setup.mjs` | Separate workload groups from entertainment membership. Browser-local bytes are content-addressed and reused across tags. Genre eligibility does not create workload or source facts. |
| `prototype/performance-beat-grid.mjs` | Measure recurring transients in decoded PCM, fit tempo and phase, and retain only locally supported spans. Static BPM metadata is not evidence of beat phase. Weak, silent, incompatible or unsupported spans publish no precise dance clock. |
| `prototype/automatic-dj.mjs` | Publish `getPerformancePlayback()` from the dominant audible deck, its unique occurrence ID, actual source position and playback-rate ramp. Muted, blocked, hidden, suspended or unowned playback cannot admit synchronized choreography. |
| `prototype/music-performance.mjs` | Compile a seeded score with reusable gestures and support paths; sample all actors from one beat; own a single removable stage. Public seams are `makePerformanceScore`, `samplePerformanceScore`, and `createMusicPerformance` with `start`, `step`, `cancel`, `snapshot`. |
| `prototype/background-colleagues.mjs` | Adapt the existing Lark/Pip walking and Spool/service-Spool rolling designs. Shoes retain planted scene coordinates; recovery shoes lift; wheels use signed distance and differential steering. Existing nondance callers remain supported. |
| `prototype/worker-groove.mjs`, `pixel-rig.js`, `cast-rig.js` | Alternate actual shoulder bearings and solve elbows toward the exact original hand matrix. Preserve measured links, prop transforms and work trajectory. Nexus lowers into a bent-arm active rest before lifting each socket; it does not extend an already straight arm. |
| `prototype/app.js` | Arbitrate ownership, apply cast-specific stage context, run one existing animation loop and cancel on higher-priority work or presentation changes. A real pen-landing flag admits local writing groove only after contact. |
| Studio and `qa/animation-audit/` | Expose 15 direct choreography cases, phased capture, actual native recordings, geometry witnesses and teardown checks. Synthetic Studio state never opens the owner's music store or consumes a live observation source. |

A playback sample contains `trackId`, unique `deckId`, `genre`, source `position` in seconds, unwrapped `beat`, instantaneous `bpm`, measured `confidence` and `playing`. The engine accepts Boy Band or K-Pop with finite reliable timing. It starts on a count, admits one routine per deck occurrence, waits 6.5-14 eligible seconds and applies a 90-150-second recurrence interval. This bounded seeded variety is the Phase 1 foundation; it is not the advanced randomized combination library.

Each score includes an entrance, synchronized eight-count phrases, a transition between formation pictures, a shared finale and a rhythmic exit. Two, three and four actors use line, chevron or stagger arrangements and left, right or split entrances. Atlas and Aureus use wider side windows so their original arms and torso do not erase the quartet.

## Original routine vocabulary

| Boy Band | K-Pop |
| --- | --- |
| **Side Pocket:** broad weight transfer, gathered elbows and a presenting sweep | **Switchframe:** stacked forearms, half-count cuts and clear freezes |
| **Walk-Up:** forward/back steps and opposing low arm swings | **Prism Relay:** a deliberate timed ripple, changes of level and a common finish |
| **Corner Answer:** diagonal call and response between members | **Compass Turn:** inward/outward facing and sequential elbow corners |

These are original robot scores derived from observed principles, rather than transcriptions of a commercial choreography. Research distinguishes actual decoded footage, instructional guidance and our design choices.

## Ownership and interruption contract

Real receipt, role attention, paper transfer, delivery and hand/prop ownership retain priority. Entertainment never advances a task, changes a work counter or supplies missing source evidence. A background routine may accompany a stable working state, but new intake or competing interaction cancels its stage.

Stop/Reset, muted or suspended audio, loss of rhythmic support, changed deck occurrence, changed source/room/Worker, hidden or reduced presentation, and disposal clear owned motion. A new occurrence must satisfy admission again. Country wardrobe and the existing bass-reactive nod keep their own prior behavior. The Worker is visibly expressive at rest and restrained during writing; hand, nib and sheet contact remain authoritative.

Phase 2 effects should read the existing occurrence identity, score beat, phase, formation and actor marks. Give lights, smoke and comedy descendants the same cancellation owner and removable stage. Do not create a second perpetual animation loop, counterfeit audio beat clock, independent work state or effect that survives cancellation.

## Qualification and repaired findings

The combined runtime passed **346 Node checks**. The generator's **162** routine/count/formation/entrance combinations were checked structurally; this is distinct from six independently inspected full-length native films and focused painted phase/contact captures. Four Workers were separately reviewed while idle and during the real local writing cycle. Final evidence indexes retain source digests, raw and derived recording paths, exact scopes and earlier failed candidates.

Independent review found and drove repairs for:

1. Bright subdivisions producing confident double-time locks on slower bass beats. The corrected detector passed the same 30-waveform non-author matrix.
2. Dancers painting over the copier and broad Workers hiding inner performers. Painter order and cast-specific sightlines were corrected and re-recorded.
3. Studio dance ownership preventing the ordinary receiving animation from advancing. Working and interrupted rehearsals now retain Studio transport while allowing canonical receiving/work frames.
4. Nexus's nearly straight arms reducing a nominal shoulder raise to about 0.24 screen pixels. A smooth lowered active rest provides real bend reserve while preserving both links and the fixed hand.
5. Working capture marks occurring after the short cycle had completed. Marks now target the measured writing passage.
6. The writing phase label preceding actual nib landing. Groove now waits for the physical landing flag and stops on thought, release or interruption.
7. A Director-only or Continuity-only update leaving the ensemble active. Fresh explicit inactive role facets now gate admission, and accepted role-attention updates clear ensemble and shoulders without replacing the audible deck.
8. Public disposal retaining choreography or Studio transport. Disposal now clears every owned motion root, clock and transport state.
9. The Studio inspection crop omitting broad-cast quartet members. The dancers-and-floor view now includes all four performers in both scene and solo exports.

Final controlled Worker comparisons in native CSS coordinates show idle shoulder travel of roughly 4.45-5.94 CSS pixels and writing travel of 1.14-1.72 pixels at the reviewed viewport. Matched groove-on/off hand and pen/paper matrices remain effectively identical; the detailed error bounds and frame counts are in the independent receipt. These are numerical supporting checks alongside actual painted motion review.

Recordings preserve normal cadence and complete entrances through cleared exits. Six compressed review films preserve all 3,398 decoded frames and their original cadence; the re-encoded copies do not retain the original encoded packets. Untouched originals remain in the Splatter audit archive. Root also inspected ordered painted phase and movement sheets. Smaller phase images or numeric coordinates alone are not the basis of approval.

The final H469/I948 comparison measured 2,604 native intervals, maximum 16.8 ms and none over 25 ms. Its separate controlled warm-cleanup checks left no detached roots or performance actors. [DELIVERY.md](DELIVERY.md) identifies exact performance sources, the frozen complete Studio regression, standalone cold checks and preservation readback. Physical speaker audition, owner visual/fatigue preference, comprehensive extended-session qualification, AV16 source acceptance and live desk adoption remain separate gates.

## Phase 2 assignment boundary

Keep native stage `agent-visualizer-polish-i-phase2` planned until assigned. Continue from the published final target and immutable runtime identified in DELIVERY.md.

Reserved work: ceiling spotlights and sweeping beams; floor smoke/fog; late arrivals; off-beat performers; solo performances; Bell interruptions and rare participation; advanced randomized combinations; comprehensive extended-session qualification.

Before expanding effects, preserve the cast sightlines, planted support/wheel rules, exact Worker contacts, current audio-confidence suppression and common cancellation path. Add each new behavior to Studio and reuse H/I's actual native recordings plus non-author continuous-motion review. A frame-only acceptance is insufficient. Do not refresh old immutable previews or deploy into a contest entry as part of the Phase 2 foundation work without its own assignment.

## Execution ownership

Root led integration and owns all Git, native board, NAV/RAM and final publication. Three additional native **GPT-6.2 Astra, Ultra reasoning** agents rotated between research/audio and Worker review, choreography and independent audio/performance review, and independent motion qualification. No model substitution was made. Package H's active source and shared records were protected by doing I development in an isolated Windows Splatter worktree; final target reconciliation is separately documented.
