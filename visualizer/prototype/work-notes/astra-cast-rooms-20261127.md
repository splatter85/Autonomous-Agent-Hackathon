# Cast and room registration

## Reviewable result

The four selectable characters now share one fixed workstation in the bright studio and the dark teal study. [Eight-pair contact sheet](../../assets/continuation-20261127/cast-and-room/cast-room-render.jpg) · [render measurements](../../assets/continuation-20261127/cast-and-room/render-measurements.json) · [sprite coordinates and SHA-256 inventory](../cast-registration.json).

Rick's standing visualizer brief calls for differentiated seated anatomy, separate arms and heads, a low spherical Atlas with a movable optic, coordinated facial motion on Nexus and fixed physical workstation geometry. The original bronze-hued robot photograph, two recovered seated sources, selected generated head poses and original room plate were already in the repository. Source main was `ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9`. The author was the requested native Astra cast/rooms helper. Native tool use supplied no verified billing data.

| Character | Visible source and moving components | Remaining qualification |
| --- | --- | --- |
| Nexus | Seated silver source supplies body, upper arms, forearms, palms and fingers. Every front expression uses its entire matched face. Blink and seven sets of gaze strips retain the matching lids and mouth. Two neutral yaw and two down poses share one neck mount. | Frontal gaze is subtle, with six source pixels between left/right dark iris centers. One sampled writing reach extends the projected links by 8.5%. |
| Atlas | Seated sphere and supports rest low in the chair. Two arms articulate separately above the worktop. A blue lens moves ±20 horizontal and ±9 vertical source pixels inside a fixed, clipped metal opening. A two-leaf shutter provides the closed state. | Limb photography supports a single camera. Fingers flex as a grouped photographic pass. The upper aperture and antenna remain fixed to the shell. |
| Aureus | The selected brass photograph supplies distinct face, torso, arms, palms and fingers. The head pivots on the neck. Photographic cheek plates and circular eyes keep their metal shape while directional views use small perspective transforms and the eyes can dim. | The source shows a standing figure. This is a seated upper-body screen arrangement behind the common desk. A separately authored seated lower body and dimensionally correct alternate camera views remain open. |

The cast module mounts the original Pixel chair and reads its canonical hand transforms. The visible limbs use each character's own shoulder and segment photography. A two-link fit reaches the same registered grip X, Y and angle during appearance changes. Held props sit between a separate palm and front finger group. The additional cast's grip motions foreshorten the captured finger group. Pixel has fuller finger articulation. These are fixed-view puppets.

## Room, provenance and regeneration

The built-in ImageGen produced a clean, unoccupied study rear wall from the original upper-panel style reference. Authoring a complete new desk would invite tube/path drift. Instead the registered plate combines that wall with the bright studio's source desk, terminals, machined tube bands, two sign faces and glass silhouettes. The transmissive glass reuses photographed highlights and samples the new room behind it. The same SVG scene paths, prop ownership, chair assembly and routes serve both rooms.

- Original study generation, 1672 × 941 RGB, SHA-256 `b8136bca10554e3ae8436f4edf7f5a4e23b727361339bb700f07dd5fc1ab427f`. [Exact prompt](../../assets/continuation-20261127/cast-and-room/study-prompt.txt).
- The Aureus full seated generation returned HTTP 400 at output moderation with category “other,” request ID `88fa3155-e03e-4967-8a5d-22e51980ae5a`. It produced zero image bytes. Its [exact request](../../assets/continuation-20261127/cast-and-room/aureus-prompt.txt) is preserved. The visible puppet uses the original photograph, SHA-256 `63e9b57ed42c11bb5a92db8c7a88830fca93b04878f77be6aac8760376999b3b`.
- [Build script](../../assets/continuation-20261127/cast-and-room/build-art.py) reproduces the source-only part extractions, small selector portraits and registered room using Pillow, NumPy, SciPy and Inkscape. It preserves all repository inputs. Browser playback needs only static files.

## Checks and review disposition

The actual production scene, Pixel rig, alternative cast rig and room module were instantiated together with a DOM harness. Sharp/librsvg rasterized 17 fixture snapshots. All eight character × environment combinations appear on the contact sheet. Additional non-Pixel frames cover neutral, working with sheet and pen, directional head/optic, recline and closed-eye poses. Both hand contacts matched Pixel's canonical X, Y and angle exactly in all 17 cases. Removing and rebuilding a rig cleaned the scene. The store matched decoded RGB for all 491,520 desktop pixels from y545 through the bottom, both sign-face test rectangles, and both terminal sample rectangles. Interactive browser selector continuity is independently covered by the integration owner; this sheet is a source render.

The runtime helper independently rendered an earlier eight-pair sheet and found Aureus's head floating above the neck. Making its selector portrait had resized the source sprite in place. The corrected atlas uses a separate thumbnail object, restores the head to 143 × 205 captured pixels and seats its bottom at local y220 over its y216 neck. A fresh independent eight-combination render verified the repair in both rooms. Front-face extraction also preserves the specular highlight at Nexus's crown.

The next art qualification is source-aligned individual finger hinges and a seated gold lower body, followed by owner visual review. An authored 3D rig would support larger yaw and depth changes at higher asset cost. A useful adjacent improvement would expose a debug overlay of projected link-length changes for physical qualification. Additional ideas outside this assigned visualizer slice were deferred.

## Confirmed-idle personalities

The cast and rooms above were preserved on the work branch at `9330bbccc64d32ba2624faa16b03b3de76b82e1a`. The subsequent pure [idle sampler](../personality.js) accepts only character, confirmed eligibility, elapsed seconds since becoming idle, and reduced-motion preference. It samples four cosmetic states: patient sitting, relaxing, dozing and waking. It returns null immediately on ineligibility or reduced motion. The application's observation, manual-control and prop-ownership gates remain the integration owner's responsibility.

Pixel and Nexus use their coordinated eye/expression sources, gaze, head attitude and shared chair recline. Atlas moves its lens and shutter inside its fixed sphere without neck rotation. Aureus changes neck posture, chair recline and optic brightness. Idle onsets are 67 to 99 seconds before dozing, depending on character. The sampler touches no hands, pens, workload state, queue, roles, timers, network or model. Physical idle pen play remains a separate choreography task.

**Actual rig samples.** The [four-robot motion study](../evidence/idle-four-robots.webp) contains 14 sampled poses per robot from the same scene, chair, rig and head modules as the app. Its [still sheet](../evidence/idle-four-robots.jpg) compares the four states. Each image label gives the elapsed time used for that specific robot. For each character, the sampler was evaluated at an early glance, three positions around relaxation, five at the beginning of dozing, then five over waking and its return to base. The source SVG was rendered through Sharp/librsvg with a DOMMatrix harness at a fixed 264 × 292 crop per subject. The WebP compresses time between labeled samples. It is a motion study of the pure sampler and rigs; the integration owner checks interaction timing in the browser. Visual review showed the Pixel eyes close/light, Atlas shutter close/open, and two humanoids settle and wake. Nexus's eyelid motion and Aureus's dimming are deliberately subtle at full-workstation scale.

| Evidence | SHA-256 |
| --- | --- |
| personality.js | `adde1ab29133eee8e9357dfc923d41e2044f2c12496af6cf5644f9c3b6ca526a` |
| personality.test.mjs | `2ff2e8c1b162d92fab0c8b808ff9a979f310ade19a5d7072f27952144f35439c` |
| idle-four-robots.webp, 1056 × 316, 14 frames | `6bc3fa334a4361b3131250544e23e274b81250fa7f74a3ae9ec8c809b86e17e8` |
| idle-four-robots.jpg, 1056 × 1264 | `aa4e843a648b159ac5fe22c8d13290e35dbecdede8964510589f57a93fb177de` |

Three tests exercise immediate eligibility/reduced-motion interruption during sleep, character-specific permitted fields, cycle coverage, repeatability and continuity at the phase boundaries. The runtime helper reviewed the sampler independently and checked 76,800 samples over more than two cycles at 60 Hz. Every profile reached all four states and the largest adjacent numeric movement was under 0.125 in its respective units. No material issue was reported in the reviewed sampler. Owner acceptance and a live idle source remain open.
