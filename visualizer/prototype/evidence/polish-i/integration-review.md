# Independent integration review

The choreography implementer reviewed the application and Studio integration authored by the integration owner. The initial subject was `6e092292566f4979b50868fbe3393018cbc964a9`, the merge of I `15493c3` with H `4695b2e`. Narrow reproductions served the immutable commit on a private loopback origin on Splatter.

## Findings at the initial pin

1. **Public disposal retained an active stage.** A native ordinary viewer reached a four-member Boy Band phrase on a real decoded 116.9996 BPM deck. After `pixelPreview.dispose()`, the audio clock was empty while the snapshot still reported an active phrase and the SVG still contained one stage and four performers. A separate controlled Studio reproduction retained the same four actors after another 1.5 seconds of simulated frames. `dispose()` cleared Worker music motion but omitted the performance engine, and the frame loop returned immediately once disposed.
2. **The Studio ensemble crop clipped the outer pair.** In the Atlas Observatory quartet at score time 6.2 seconds, the inspection view used horizontal scene limits 250 through 1290. At a 1536 px viewport the two outer dancer bounds were −317 through −178 and 1637 through 1763 px. Both were fully cropped while the production scene used the intended wide marks.
3. **A Director-only source cut retained the dance.** A fresh snapshot changed `director` from false to true while leaving idle activity and the empty queue unchanged. The ordinary viewer continued the same four-actor phrase on the same measured deck. Its sampled left shoulder lift was 3.77 px after the updated source had been accepted. The source represents role facts independently of the activity phase and queue. Neither dance eligibility nor shoulder eligibility checked those facts.

## Independent repair verification

The two repaired source files matched the Git objects in `948195764233bf4d30d7c94d2b80d145c1bb07e8` byte for byte. All three review findings are closed.

| Ordinary native case | Before the change of state | Observed after the change of state |
| --- | --- | --- |
| Director-only source update | Four members, running 116.9996 BPM deck, right shoulder lifted 5.94 px | Director true, same running deck and idle source, zero stages and actors, both shoulder lifts zero |
| Continuity-only source update | Four members, running 116.9996 BPM deck, right shoulder lifted 5.98 px | Continuity true, same running deck and idle source, zero stages and actors, both shoulder lifts zero |
| Direct public disposal | Four members, running 116.9996 BPM deck, right shoulder lifted 5.98 px | Empty audio clock, inactive performance, zero stages and actors, both shoulder lifts zero |

All three cases used separate fresh native Chromium contexts on private loopback. Each began from an admitted ordinary phrase on the decoded 117 BPM fixture. The source tests changed one role fact while keeping the activity and queue constant. The role gate also requires current, explicitly quiet observed role facets for new choreography. Existing Country and legacy audio motion keep their established eligibility paths.

At the 6,200 ms public Studio bookmark, the repaired Ensemble view contained the full quartet for Atlas in the Observatory and Aureus in the Conservatory. On the 1536 px viewing surface, the two outer bounds were 35–129 and 1358–1444 px. The exported 1536 × 865 scene PNGs showed all four distinct dancers. The Atlas foreground arm naturally overlapped part of the inner-right performer, while its head and gesture remained readable. The solo exports also included all four. Direct Studio disposal returned zero stages, zero actors, inactive performance and stopped Studio transport. All seven post-repair browser contexts reported zero page errors.

| Repaired source | SHA-256 of served bytes and pinned Git object |
| --- | --- |
| `app.js` | `b972c1396692af26e159d0be48f48427e8a367bd1743c2aa0c4320d7cfe8cf92` |
| `test-studio-inspector.mjs` | `547f195d0777cb01e464abfbedea2ac76f34d98cd67876e0ca9ece6adade8af3` |

The normal Atlas export SHA-256 was `05b73f4a53d500cb964ffda0314b8eeb8a89cca24b1adcf2d06e90983bf8002b`. The Aureus export was `2bb197908f9330b973aa7ef4d54ab87daced73217ce9e334fed6d7bc638848f1`. The two solo exports were identical at `9b58421817de7d7a0a35bf7872b095ddfb9f7ebc18d5ac587901427d9c30d58a` because the solo view hides the foreground Worker and room. The reviewed contact/priority paths and the Phase 1 scope have no outstanding blocker.

## Ownership and preserved behavior

The ordinary viewer requests the performance clock from the actual dominant deck. The clock requires an eligible tag and local acoustic evidence. The explicit Studio clock is confined to its isolated preview child. Accepted local intake and work transitions, Stop/Reset, room changes, hidden presentation and muted audio release the ensemble through the shared owner. The office scheduler, window events and idle poses defer while the stage is active. The Country wardrobe continues to use its original audible Country membership and hand-clearance gate.

Pixel reconstructs elbow and wrist matrices around the original hand frame. The other three rigs use the existing wrist target and solve the elbow after shoulder displacement. The landed-ink flag gates local writing accents. H's fresh explicit-view guard discards held blend weights in both immediate pose changes and restarted work tweens. The merge added those two guards to I without modifying its Studio runtime. Snapshot phase, occurrence, beat and formation provide the extension point for later effects.

## Reviewed bytes

Paths are relative to `visualizer/prototype`. The SHA-256 values below come from the initial pinned Git objects.

| Source | SHA-256 |
| --- | --- |
| `app.js` | `5895c7271360f1c4290ea61bda15debcf41ee42f2257a12588aaec702c113827` |
| `test-studio-runtime.mjs` | `11967320b40eef7da99e22f32d17b9702c262b7013674682ff0a0a207c75a6cc` |
| `test-studio-catalog.mjs` | `5cfdce6adb349874e7ec13a37d6300233589814984d8d08f218bbd0c71222808` |
| `test-studio-inspector.mjs` | `f0d709b6c91201d85833f8dc8828a7a0dfd304010a1aa33e4e11bb793f8db2dc` |
| `worker-groove.mjs` | `ed85d174666a8c85700f2b5bcc3ffe790ac5deb04d8ae757ac09f2ae157e3819` |
| `pixel-rig.js` | `798ebab1e7fc03c1c7fed650bc1874b6a99f8efa73d178d55f0c2d92f748bd68` |
| `cast-rig.js` | `31f14b1caeceecec1ce25c34b08d5e7202e6907a94d8ab65a3c7d45b5893a4d4` |
| `automatic-dj.mjs` | `22716a58d395f9003d30558ea4f7ef6c21b502ab1c6b77bb3879a46f673ff235` |
| `music-performance.mjs` | `a680c0c1611bfa56b7f002838cfddbc093af79ee46950344d063875015d5a4aa` |
