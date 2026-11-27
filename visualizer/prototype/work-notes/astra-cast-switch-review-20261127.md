# Independent cast, room and carrier review

**Candidate.** Built-in appearance selectors, fixture controls and full source choreography sampled through their actual listeners. The isolated candidate combined the grip worker's revised carrier scene with the integration owner's idle changes. [Source fixture](../qa/choreography-check.mjs) supplied virtual frames and SVG elements. An independent local harness connected the source HTML children and selector handlers, exercised the real dynamic imports, and evaluated the relevant character-hide CSS selectors against the actual constructed SVG ancestry. Browser interaction and browser paint are separate integration evidence.

| File | Reviewed SHA-256 |
| --- | --- |
| app.js | `bea4886d8e00de0a876ca3009bb7890c8d525fd0be7d1dd1a69013656e627b96` |
| scene.js | `df8d607252becc8d719731e14ae4b17a48d0ca1796191f145412d62b273d2329` |
| motion.js | `1736e317ed5a88640b7bcf111c19f0d9b4177886d0c7cd5ada832b87492fafb9` |
| pixel-rig.js | `413402fedbf5183a56abe71c374fea0b1e2191907413b1218694c9e50641950d` |
| cast-rig.js | `cd2680dcced5830eb913ad9f05d834ecfd10c9255e7dac2ea78d5512c0efe8fa` |

## Initial outcome and held-object evidence

Each robot ran all four authored outcomes once at full motion and once at reduced motion. All 32 completed. The four characters produced the same counts for the same observed fixture. Both outgoing scenarios had one delivery and one departure. Both other scenarios had zero.

| Outcome | Received | Completed | Dispatched | Unresolved | Full / reduced sampled frames per robot |
| --- | ---: | ---: | ---: | ---: | ---: |
| Complete and send | 1 | 1 | 1 | 0 | 836 / 51 |
| Complete locally | 1 | 1 | 0 | 0 | 505 / 34 |
| Flagged intake directly to review | 1 | 0 | 0 | 1 | 255 / 11 |
| Safe result and independent review note | 1 | 1 | 1 | 1 | 927 / 55 |

At 48 separately reached held-object checkpoints the test changed room, selected another robot, toggled fallback and restored the primary robot. The dispatch and split scenarios also tested a two-hand carrier-and-cap hold. At every normal or reduced frame, the selected prop's designated pinch, transformed into scene pixels, stayed within 0.000001 of its owning grip. At each appearance swap, the entire workload state, active phase, busy flag, logical owner and visible world transform survived. All five transient nodes retained object identity and appeared exactly once in the mounted scene. Sixteen additional mid-flight swaps preserved the visible outbound capsule position across room and robot selection. The 10,696 frames produced no application errors.

**Initial fallback finding.** The character, shared chair and actual arm groups all matched the hidden CSS, including the cast driver's chair. Indicators and the review stack remained visible. The fallback also hid any transient object inside a hand group. This affected a held sheet and a held carrier and cap. The visual object and work state survived and reappeared on restoring art. This was reported to the integration owner against the control's “Hide character art” scope.

## Final fallback and incoming-carrier recheck

The repaired **app.js** SHA-256 is `351da756d13df43a83202d90f136c9c0aaf5b99630b5126bd99d2dd14463d51a`. The matching **scene.js** is `3cb37b6de0a5c90a4e4e2d1a287b54bfa7b7a174050d49f7786237ef5498abc2`. Its scene adds a sixth transient prop for incoming capsules. The same motion and rig module hashes above still apply. The source stylesheet SHA-256 is `4e0c4dc5709bc7c755a6bb8b1d89f3ab8ed090ca7c5ce0a73eb5cd0201298249`.

All **32 full app-control scenarios passed again**, totaling 10,972 normal-motion and 620 reduced-motion frames. The per-robot counts stayed as listed above. The longer normal intake added 55 sampled frames per scenario, and the reduced path added one. No application errors were observed.

- Across 96 held-prop fallback checks covering paper, pen, review note, cap and carrier, each logically held prop moved into the visible scene layer while character art was hidden and returned to its wrist on restoration. Its world transform and logical owner survived both operations. The complete character, including the chair, still hid. The indicators and review stack stayed visible.
- At the 48 held checkpoints, additional appearance swaps with art both visible and hidden preserved cumulative work state, all six actual prop-node identities, exact grip contacts, work phase and visible prop coordinates. Sixteen outbound in-flight swaps likewise preserved the outgoing capsule.
- Across all 16 normal-motion exercises the incoming capsule appeared in 54 sampled frames per run, 864 in total. Received remained at its preceding value until the incoming trip ended and the printer presented the new assignment. The separate outgoing carrier stayed on its work surface. A robot and room change during each of the 16 incoming flights preserved both transforms. Reduced motion skipped the visual incoming trip and settled on the same counts. This is fixture behavior; no real receipt or dispatch is claimed.

## Art preservation

The independently supplied main-tree inventory at tree `758da06b292ed3dda5dee8d34a502ca274c06f98` contains 12 recovered rasters, 13 prior generated rasters, six selected references and one earlier concept. All 32 local files matched both the tree's size and Git blob identity, using SHA-1 of the Git blob header plus file bytes. Total size was 20,746,652 bytes.

The cast checkpoint `9330bbccc64d32ba2624faa16b03b3de76b82e1a` supplied a second reference. GitHub returned the 17 corresponding blob identities. All 13 files in the cast-and-room asset directory and all three cast/room code/registration files matched exactly. The remaining C5 file is the author's work note. Its original 6,049 bytes are the exact prefix of the authorized 9,084-byte note with the new idle evidence appended. The separately added personality source, tests, WebP and still sheet are recorded in that note.

## Dispatch MP4 v2 visual review

The [dispatch recording](../evidence/pixel-dispatch-motion-v2.mp4), SHA-256 `de6d67ac65f673f43062be2d1cbae2b28ca842a7053eecebe81a1bc401f8e7fb`, decodes as 370 H.264 frames at 1024 × 616 and 12.5 frames per second, lasting 29.60 seconds. FFplay completed the uninterrupted stream on a headless SDL software display. I visually inspected decoded full-width frames, a one-second sequence through the entire recording, native-pixel cap/loading crops, and every decoded frame within the 18.6–19.7-second fold interval.

Pixel reads as a worker: its attention moves from printer to sheet, its right hand writes while the other steadies the page, and the completed result travels to the right port. Around 16–24 seconds one hand supports the green carrier while the other parks the brass cap, brings the paper roll to the open end, and replaces the cap. On release the same closed carrier is visible in the right tube. At the end the hands return to the mat, the outlet is clear, and the visible totals remain Received 1, Completed 1, Needs review 0.

Three details still show the limits of this performance at its intended width. The small brass cap is mostly covered by the fingers during release and replacement; it reads best when parked against the dark mat. As the sheet rolls up, its printed lines flatten and fade while a cylinder appears under a near-stationary hand. During dispatch the open hand stays extended at the outlet for most of the roughly two-second tube trip before the chair and robot return to center. The cycle communicates what happened throughout; physically articulated rolling and a more immediate hand withdrawal would make it feel closer to a filmed employee. This individual review covered the recording and source-rendered performance. The integration owner separately reviewed actual Chrome motion.

## Simplified workstation and work list

Rick asked for the workstation and a compact expandable list of work, with a green completion check and a warning triangle for review. The normal source layout exposes the primary preview action, robot picker, two room choices and native expandable work summaries. All 55 previous IDs were preserved when moving the sample controls, observation inspector, expressions, sliders and diagnostic switches into the closed Animation lab. The work list follows the desk in the reading order and moves beneath it at narrow widths. Status text accompanies decorative SVG markers, and native summaries retain keyboard activation.

Reviewing the integrated work-row renderer identified a mixed outcome that initially hid the completed check whenever a review note remained. The accepted correction uses a compact check and triangle side by side under the shared “Completed · Needs review” status. Saved-export reviews still use separate rows when the source supplies no item-to-review link. The [prototype README](../README.md) now leads with the workstation and expandable work list, then documents the optional lab.

I independently inspected the integration owner's [desktop capture](../evidence/clean-work-list-desktop-c7.jpg) and [narrow capture](../evidence/clean-work-list-narrow-c7.jpg). The desktop desk occupies nearly three quarters of the usable width. Its adjacent Work panel shows the expanded third assignment with both the green check and amber triangle beside “Completed · Needs review.” The two collapsed rows below it show their respective symbols, labels and disclosure arrows. The Animation lab appears as one closed summary beneath the desk. At a 375 CSS pixel content width the same desk precedes a full-width Work list. The expanded review history wraps within the card, the completed row remains identifiable below it, and the text beneath the scene repeats the small in-scene counters. Both captures support the requested hierarchy. The integration owner separately confirmed keyboard disclosure, preserved expansion after updates and equal mobile client and scroll widths.
