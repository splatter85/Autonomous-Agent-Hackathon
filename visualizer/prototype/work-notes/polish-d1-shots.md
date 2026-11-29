# D1 automatic camera shot design

The workbench is the establishing shot. Each work closeup pairs the robot's face or optic with its pen and paper. The desk and painted tube mouths still give the viewer a sense of scale and direction. Each action uses one fixed rectangle for its whole visit.

## Four cast compositions

Coordinates use the existing 1536 × 865 scene. Each tuple gives the left edge, top edge and width. Height follows the native aspect ratio.

| Cast | Sheet and pen | Wrist and keepsake | Composition |
| --- | --- | --- | --- |
| Pixel | 220, 139, 1024 | 248, 145, 1000 | Leave room around the large helmet and both ear cups. Keep the face, both hands and the sheet in the same triangle. |
| Sonny (`nexus`) | 190, 71, 1088 | 226, 76, 1064 | Give the tall crown headroom. The lower edge clears the sheet during a nib stroke, including the shadow below it. |
| Atlas | 202, 208, 1008 | 244, 218, 992 | Lower the frame around the optic and work mat. Preserve both wide arm arcs and the shoulders above the shell. |
| C-3PO (`aureus`) | 215, 113, 1024 | 238, 117, 1016 | Keep the brass face and outward elbow visible together. The small shift right for the duck or wrist retains the entire hand. |

The work shot starts once the first nib stroke has landed and the working face has settled. Its 650 ms move in, 550 ms hold and 650 ms release fit inside the unpressured writing passage. The camera can settle while the hand moves and the viewer can see what changes on the page. The short read dwell plays in the normal workstation view. The character shot includes the rubber duck's first squeeze, the glance around the room and the return of attention to the object. A wrist check qualifies as the arm rises and during the knuckle inspection. Stowing a prop and retrieving it from behind the desk remain in the wide view.

The window is an ensemble view. Its upper edge shares the top of the registered room plate, and the two role signs remain in frame. The bright room uses (147, 0, 1242), study (141, 0, 1254), observatory (143, 0, 1250), and conservatory (145, 0, 1246). The camera stays put as the event crosses the glass. In test crops on the original renders, narrower windows grazed the count housings and pending plaque. All four final room compositions contain those labels.

## Selection and provenance

The app supplies an actual held-pen action with an occurrence ID, an existing desk snapshot, or the current window event. Work takes priority, followed by a visible desk action and then a window event. The named window event must belong to that room and its sampled progress must fall between 0.12 and 0.75. A visible preview follows the same geometry as a naturally scheduled event. The selector reads its inputs and returns a target. Camera timing and accessibility controls belong to the director and app.

## Design evidence

The source for the initial geometry was the qualified workstation at `86ce15839b5a65197b5c40c91cbc29bc4671a652`. On Splatter, the design review used the four cast captures under `20261128-qualified-repairs/a-work-corrected` and actual duck and writing frames under `20261129-polish-bc-final/visual/full-cast` in the historical audit archive. Four room-event images came from [the atmosphere evidence](../evidence/polish-atmosphere/).

The archive writing-frame samples were Pixel and Nexus `work-local/0452.jpg`, and Atlas and Aureus `work-local/0417.jpg`. Each showed the face or optic, pen, sheet, hands and outboard arm in a single frame. In the archived read and write captures, the smallest margin from the cast crown estimate, arm anchors or primary prop center to a proposed work-frame edge was 38.8 scene pixels during Nexus's reach. That distance measures those sample points. The image review also checked page edges, lettering and visible silhouettes.

The focused selector tests exercise frozen per-cast frames, owner/depth and stage gates, captured-event identity, explicit previews, precedence, the window progress limits and bounds. An independent director exercise on Splatter sampled 1,108 frames at 17 ms intervals across the four cast rectangles. It interrupted a duck shot during entry with a higher-priority work occurrence while also testing an interaction hold. The held frames stayed fixed, the interruption returned the existing view to the exact wide rectangle and a fresh post-cooldown occurrence reached the expected hold and release boundaries.

## Independent D1 render review on Splatter

The full local archive for this review is `C:\Users\splat\agent-visualizer-visual-audits\polish-d1-20261129`.

The initial `controlled-01/pixel-work-hold.jpg` enlarged two rows of cyan eyes during the existing transition from thinking to writing. The matched baseline, camera-off and camera-on samples in `pixel-blend-01/face-pairs.jpg` show the same head-art transition. After the camera moved its first work admission to a landed nib, the ordinary and extended Pixel sequences in `controlled-02` each showed a single eye pair throughout the displayed entry, hold and return. The browser checked 49 magnified frames at 32 ms sampling in each sequence, with zero double exposures. Both sequences had already returned to exact wide while the writing phase was still active. Nominally the 1,850 ms visit leaves 350 ms within the 2,200 ms unpressured writing passage.

The non-author review covered all 45 final controlled stills. There are five images per visit showing the wide setup, move in, hold, return and exact wide restoration. Four robots write in their own rooms. Pixel squeezes the duck, Sonny inspects the keepsake, Atlas raises its wrist, and C-3PO's conservatory butterfly crosses the window. The ninth visit follows Pixel during extended work. The paper around the nib, Sonny's tall crown, Atlas's outward arm links, C-3PO's elbow and the small held objects remain inside their respective holds. The window retains the role lights, count housings and pending plaque. The ordinary desk view resumes while the physical scene continues. The controlled browser's cooldown test kept a fresh wrist occurrence wide and admitted a later fresh occurrence after the cooldown.

The independent combined director and selector test run passed 12/12 after the shorter work timing landed. It included the new writing-phase boundary case and the existing interruption, interaction hold and 55-second cooldown checks.

The independent actual-image-failure case under `active-art-loss-01` replaced the active Pixel face image with an unavailable loopback URL while the duck closeup was held. Chromium received HTTP 404. In that same presentation frame at 25,120 ms, the SVG returned to `0 0 1536 865`. A new wrist check stayed wide at 84,640 ms. Activating the existing Retry Pixel artwork button restored the next fresh duck closeup at 91,712 ms. Work facts and journal entries matched their initial values. The script, before/failure/guard/retry images, source hashes and receipt are in `verify.mjs` and `verification.json` alongside the four JPEGs.

### Native playback

The four real-time Chromium traces under `native-02` sampled the rendered SVG viewBox. All four moved monotonically into and out of a fixed, in-bounds frame, retained the plate aspect and restored `0 0 1536 865`.

| Recorded action | Move in | Fixed hold | Return | Measured hold scale |
| --- | ---: | ---: | ---: | ---: |
| Pixel writes | 667 ms | 550 ms | 650 ms | 1.50× |
| Sonny squeezes the duck | 867 ms | 2,200 ms | 1,050 ms | 1.44× |
| Atlas checks its wrist | 866 ms | 1,367 ms | 1,050 ms | 1.55× |
| C-3PO's conservatory butterfly | 850 ms | 2,217 ms | 1,050 ms | 1.23× |

The shorter Atlas hold ends as the wrist starts lowering. Independent visual inspection of `native-02/native-geometry-contact.jpg` confirmed a single approach, steady composition, return and restored workstation in each row. Pixel's writing hold preserves one eye pair and clear contact on the page. The architecture stays fixed around the butterfly's path. The original derived sheet used approximate end-of-video clock alignment and mislabeled phases. The corrected sheet and `native-02/decoded-geometry.json` identify frames by the room geometry visible at their actual encoded timestamps.
