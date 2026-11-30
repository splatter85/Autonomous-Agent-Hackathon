# Phase 2 qualification

## Pre-freeze findings

The independent motion reviewer recorded the Atlas / Observatory Bell-join rehearsal in visible Chromium on Windows Splatter, with a native animation clock and the explicit score seed `audit:.17:0`. Bell's first staging hid his lower chassis and partially hid his gesture behind the dispatch rim during the featured join. Moving the two characters to the far-right aisle exposed their heads, arms and wheels. The second recording showed both wheel pairs above the skirting-to-floor seam. A third recording verified both chassis at the rear floor edge throughout the shared accent. The figures stayed clear of the pipe and the right frame edge. These three captures identify their own served bytes and predate the release candidate.

| Capture | Rendered observation | Original evidence on Splatter |
| --- | --- | --- |
| First Bell-join rehearsal | Dispatch rim crossed Bell's lower chassis during the shared count. | `package-i-phase2/sanity-bell-1/motion/atlas-dance.story-bell-join-observatory-take0/bell-cue-inspection.jpg` |
| Rehearsal with wider spacing | Both hands and chassis became visible. Their wheels appeared suspended above the floor. | `package-i-phase2/sanity-bell-2/motion/atlas-dance.story-bell-join-observatory-take0/bell-revised.jpg` |
| Rehearsal with corrected floor contact | Both sets of wheels met the floor/skirting edge throughout the shared response, with the two silhouettes still distinct. | `package-i-phase2/sanity-bell-3/motion/atlas-dance.story-bell-join-observatory-take0/bell-grounded.jpg` |

Original evidence paths are relative to `C:\Users\splat\agent-visualizer-visual-audits`. Phase 1's six normal-clock recordings retain their own source hashes and historical headless browser mode.

## Rejected candidate c650284

The first frozen candidate produced 11 headed films with independently verified source digests. The Bell aisle passed its targeted recheck. Main-stage review of all 554 Atlas solo frames showed Spool rolling into the left pocket, answering with both articulated arms, then leaving the same pocket. With its wheels against the Observatory wall panels, it appeared suspended above the painted floor. The Nexus wrong-count walkers stood on the dark Study window molding. Pixel's late dancer reached the left opening with the matching Bright-room problem. An independent second reviewer found the same defect in the other three seated-Worker solo contexts. The corrected Bell aisle provided an in-frame comparison on the same source.

The rejected original WebMs and full-rate decoded pages remain at `package-i-phase2/c650284/films`. The 11 existing viewing copies were relocated intact to `evidence/polish-i-phase2/qualification/failed-c650284`. Its relocation register preserves every raw and viewing hash and the original paths. The four side-by-side floor witnesses in the private archive use the native 7.20-second source frame. They supplement the continuous review.

The first ordinary writing recording on this candidate found a QA timing error. The viewer had a real decoded 117 BPM deck at measured confidence 0.9854 and was entering an actual landed pen pass. Its first sample after landing preceded the shoulder ramp. The corrected harness retains those transition frames and requires independently observed positive loaded poses on both sides.

## Restaging and physical contact

After the first floor repair, Atlas's soloist reached the actual floor behind the desk. Its wheels disappeared behind the intake-side tabletop during the spotlight. In the Study, the seated Worker's arm and copier concealed most of the wrong-count performer's chassis. The next version placed the soloist and featured comedy pair in the open right aisle. Their heads, articulated hands and bodies became visible. Enlarged native frames still showed the desk's edge clipping the wheels and walking shoes by several pixels.

The final registration follows the visible rear edge of the physical foreground desk. A six-case matched paint check at four clock positions showed complete wheel circles, planted walking shoes and clear arm silhouettes with each of the four seated Workers. The right fixtures now land on the visible featured actors. Their moving pastel reflections and low wisps show at the floor while the intake, dispatch and seated Worker retain foreground priority. The integrated Bell/Atlas pre-freeze film recorded 559 consecutive native frames over 22.32 seconds, with the two robots approaching, answering, separating and clearing the aisle in order.

The preserved receipts in `qualification/floor-repair-trials-v2.json` and `qualification/focal-and-light-trials-v3.json` identify each intermediate working-source film. The sharp matched images in `qualification/floor-repair` carry individual hashes and the measured source digests. These interim reproducers complement the final source-pinned films.

## Reproduction

Run from `visualizer/prototype` on Splatter with Node, Playwright Core, Python with Pillow and websockets, ffmpeg, ffprobe and installed Google Chrome for the native visibility check. Assign `PLAYWRIGHT_MODULE` to the installed Playwright module documented in `qa/animation-audit/README.md`. Each capture needs a fresh destination.

```powershell
node qa/polish-i2-films.mjs NEW_ARCHIVE NEW_EVIDENCE FULL_CANDIDATE
node qa/polish-i2-contexts.mjs NEW_CONTEXTS FULL_CANDIDATE
node qa/polish-i2-session.mjs NEW_GATES FULL_CANDIDATE gates
node qa/polish-i2-session.mjs NEW_SOAK FULL_CANDIDATE soak
node qa/polish-i2-performance.mjs NEW_TIMING FULL_PHASE1_RUNTIME FULL_CANDIDATE
node qa/polish-i2-writing-review.mjs NEW_WRITING FULL_CANDIDATE all
node qa/polish-i2-session.mjs NEW_PICKER_RETRY FULL_CANDIDATE gates worker
python -B qa/polish-i2-native-visibility.py NEW_NATIVE_VISIBILITY FULL_CANDIDATE
node qa/polish-g-studio-full-check.mjs NEW_STUDIO_REGRESSION
node qa/polish-i-cold-export.mjs IMMUTABLE_DIRECTORY NEW_INHERITED_COLD FULL_CANDIDATE
node qa/polish-i2-cold-export.mjs IMMUTABLE_DIRECTORY NEW_DEPLOYED_COLD FULL_CANDIDATE http://127.0.0.1:58026/
```

The public Studio recipes use a synthetic 120 BPM clock. The normal viewer tests load and decode authored PCM in the actual Web Audio playback owner. The extended ordinary session uses one browser context, a natural DJ queue, and the production admission cooldown. The timing comparison records native RAF intervals and CDP main-thread metrics with no video encoding during measured windows. Separate controlled-clock repetitions inspect settled DOM elements, listeners and detached visual owners.

The full-rate review utility reads timestamps from the original WebM and displays every decoded frame in order. Each tile carries the original frame index and presentation time. Full-scene sheets retain the fixtures and approaches. Larger crops expose the focal performer and partner through the same uninterrupted sequence. Viewing copies carry their own hash and must match the source recording's frame count and relative presentation times.

## Frozen source and continuous motion

The approved runtime is `b021dd4961e4768822f4d1619549cc0f617c0629`. Fourteen visible-Chromium Studio films preserve 7,577 native frames and 302.52 seconds of original first-to-last presentation time. Each viewing MP4 has the same count and relative timestamps as its WebM. The 14 MP4s total 18,788,340 bytes. Each take verified 84 or 88 distinct served files against the Git source. The browser was Chromium 156.0.8078.4 on Windows Splatter at 1536 by 1000.

The independently authored story review covers the late arrival, missed count, true Atlas solo, Bell investigation, interruption and join, the seated Worker answer and work-priority cancellation. It identifies each focal region, complete frame range, physical observation and original/video hashes. The seven-look independent lighting review covers 3,907 native frames and records wide-stage sweeps, low fog, visible floor contact, room brightness, idle and settle. The Studio explicitly forces some Bell/solo lighting combinations for visual inspection. Separate production-policy tests simulate 6,000 seeded, eligible deck decisions and enforce the actual combination, recurrence and spacing rules. Those accelerated decisions are separate from the ordinary wall-clock session.

- [Qualification index, runner hashes and measured limits](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/qualification-index.json)
- [Story motion review and frame ranges](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/story-motion-review.json)
- [Independent lighting and fog review](../../../visualizer/prototype/evidence/polish-i-phase2/comedy-author/independent-effects-review.md)
- [Independent cascade entrance, phrase and exit review of 562 contiguous frames](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/root-cascade-review.md)
- [Per-film native receipts](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/receipts)
- [Frame-time-matched viewing copies](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/films)
- [Painted contact measurements](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/painted-support.json)

True one-member films use Spool with each of the four seated Workers plus the seeded Lark/Nexus and Pip/Aureus walking soloists. Across the screened contact traces, the worst per-walker 95th percentile for the smaller of the two consecutive, painted shoe-tip displacements was 0.947 px. The 99th percentile was at most 1.198 px. Each measurement requires a fully onscreen, opaque mover, over 0.7 px body travel and consecutive draw callbacks no more than 45 ms apart. Rolling hub changes accompany visible travel across the rolling cases and the recorded depth order has zero inversions. The independent solo review also retained a 10.85 px displacement across a 129.9 ms Lark entrance capture gap. At smaller subdivisions that interval spans two support exchanges. The long capture gap is outside the short-callback statistics above. [Independent solo and ordinary writing review](../../../visualizer/prototype/evidence/polish-i-phase2/worker-review/FINAL-MOTION-REVIEW.md)

## Writing and repeated contexts

The normal viewer decoded the authored 117 BPM fixture and admitted the two-sided answer during actual local writing. Both shoulder peaks occurred with the nib on the page, a held pen, visible ink and measured deck confidence 0.985435. The ordinary ink counts at the left and right peaks were 340 and 354. Four separate, pose-matched controlled trials exercised actual landed writing with and without the canonical cue on each cast rig. Peak active-side shoulder displacements spanned 0.786 to 1.595. The largest measured change of nib location on the sheet was 0.000210. The largest wrist/grip coordinate difference was below 0.0000000000005. The matched trials used a QA-only response shim on the cue page and track the unchanged control source independently. [Writing receipt](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/writing-summary.json) [Ordinary 45.48-second writing film](../../../visualizer/prototype/evidence/polish-i-phase2/worker-review/b021dd4-ordinary-writing.mp4)

The 18 public additions, four Workers and four rooms yielded 288 structural scores and 23,328 half-beat samples. Forty-six independently rendered Studio rehearsals covered all 16 cast/room pairs, including true solo in each. After a warmed baseline and 28 additional complete/Stop/Reset cycles, all five post-GC reads returned one document, 1,807 live elements, 3,055 DOM nodes, 151 listeners and zero detached owned theater nodes. Reported live JS heap increased from 4,982,916 to 5,081,480 bytes across that bounded sweep. [Context and resource receipt](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/contexts-summary.json)

## Ordinary lifecycle and wall-clock session

All 11 ordinary boundary cases passed with the real 117 BPM deck. The stage was illuminated before each transition and cleared its music-performance/performer/effect nodes. Stop, Reset, mute, reduced motion, room change, accepted current-work snapshot, source loss/recovery, audio suspension/resumption and disposal passed in the first bundle. The visible character picker verified Atlas selection on a targeted rerun. Under Playwright, neither the initial cover tab nor minimizing its own window changed document.hidden. A separate installed-Chrome run then switched between two tabs in the same temporary window and recorded trusted hidden and visible events. The product handler cleared the illuminated score before the hidden-event observer ran, and restoration kept it cleared. [Ordinary gate checkpoints](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/ordinary-gates.json) [Original and updated QA driver hashes](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/gate-driver-provenance.json)

The first wall-clock attempt retained 448 observations across 294.33 seconds. It recorded 3 natural performances and 6 decks before the Playwright target closed. Its terminal error and last completed resource window remain in [the interrupted attempt](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/ordinary-soak-interrupted.json).

The ordinary session ran 360.19 seconds of wall time in one visible browser context. It observed 8 distinct decoded DJ decks and 3 naturally admitted performances, with at most 1 stage present at a time. The fixture source stayed idle and accepted 0 items. Playback alternated authored 117 BPM Boy Band and 123 BPM K-Pop tracks. Production recurrence, loudness and confidence policy applied throughout. Muting cleared the session at the end. The final post-GC state contained 0 detached roots and 0 live theater-owned elements. [Timed ordinary session and resource windows](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/ordinary-soak.json)

Across 547 observations and 11 completed 30-second resource windows, warm and settled browser measurements both reported 2 documents and 171 listeners. Live elements changed from 1,805 to 2,072, DOM nodes from 3,072 to 3,338 and post-GC JS heap from 4,489,704 to 5,548,344 bytes. Both bookends had zero detached roots and zero theater-owned elements.

The visible temporal measurements cover this bounded session on Splatter. Web Audio decoded and advanced the fixture, and the browser launch muted physical speaker output.

## Matched performance

Twelve fresh visible-Chromium contexts compared the immutable Phase 1 runtime `948195764233bf4d30d7c94d2b80d145c1bb07e8` with Phase 2. Each scenario used the order Phase 1, Phase 2, Phase 2, Phase 1. The quartet in Phase 2 included its new theatrical effects. Two writing windows per version started at actual nib landing. The table reports the average of the two per-window 95th-percentile frame intervals and the mean measured main-thread task cost per frame. [Per-window inputs and measurements](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/matched-performance.json)

| Scenario | Phase 1 frame p95 (ms) | Phase 2 frame p95 (ms) | Phase 1 task ms/frame | Phase 2 task ms/frame |
| --- | ---: | ---: | ---: | ---: |
| idle | 8.40 | 8.40 | 0.266 | 0.280 |
| quartet | 8.40 | 16.75 | 2.016 | 2.204 |
| writing | 8.40 | 8.40 | 1.749 | 1.881 |

At a 120 Hz display cadence, the two Phase 2 neon-tide quartet windows had p95 intervals of 16.8 and 16.7 ms. One interval reached 33.3 ms. Both Phase 1 quartet windows had p95 8.4 ms. Idle and landed-writing p95 stayed 8.4 ms in both versions. These measurements cover the three sampled scenarios on this Splatter host.

## Studio and immutable export

The final candidate ran the established public Studio regression in its original headless browser mode and exercised all 240 callable rows, 27 reference rows and 12 deferred cases. Transport, storage/source isolation, mobile layout, boot recovery, ordinary-workshop isolation and error-free completion passed. All 97 served file hashes were checked against the frozen source. [Full Studio regression](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/full-studio-summary.json)

The inherited headless release probe verified 89 manifest-bound resources on its temporary loopback server. A separate visible-Chromium probe opened the published numeric listener http://127.0.0.1:58026/ in fresh contexts and verified 89 distinct fetched resources by SHA-256 (82 ordinary, 87 Studio). The ordinary page opened in Demonstration mode with no live observation or active deck. The public Studio buttons ran Bell Join with neon-tide and a one-member Solo with rose-fan, then cleared all owned nodes on Stop. The Studio recorded zero DJ/observation configuration requests and zero watched storage, IndexedDB or lock operations. Both probes exercised the frozen candidate's immutable copy, with release-manifest SHA-256 `7054aab2c576890b1e229e52ef87fd12c45635cb087f24910569ddedf987cfc3`. [Inherited cold readback](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/cold-inherited.json) [Published-listener cold readback](../../../visualizer/prototype/evidence/polish-i-phase2/qualification/cold-deployed.json)
