# Pixel rig work record

Scope: browser-rendered Pixel, chair and contact geometry for the local demonstration. No runtime, account or live data access. No original artwork edits.

## Checkpoint 1 — inspected sources

The 1086 × 1448 armless seated JPEG (C4E791DF is the complete Pixel, D5959A51 the armless version) and left/right arm PNGs (3A47FFBF, AA2F000D) retain matching placement. The shoulder, elbow and wrist have hard joint seams that can be separated with SVG clips and moved in a parent/child transform chain. The separate 1672 × 941 chair (92BEBF66) includes its base, separate from both arm sprites. The cyan crescent overlays (DDDBE66D, FA14BA64) are distinct from the front image's baked eyes. The generated neutral yaw and downward head candidates require their own neck registrations; the original file canvases differ from their visible bounds.

Read SCENE_AND_ASSETS, MOTION_AND_STATES, WORKFLOW_AND_RENDERING, BUILD_PROMPTS and FACIAL_EXPRESSIONS. Planned checks include both arm chains, neck movement, base planting, source-image clipping and visible grip anchors. Atlas, Nexus, Aureus, runtime state, dashboard UI and repository publication belong to other owners.

## Checkpoint 2 — implementation

Deliverable: `prototype/pixel-rig.js`. It exports `createPixelRig({chairLayer,bodyLayer,armLayer,assetBase,idPrefix})`. The body and each joint draw the recovered photographic source. All geometry edits are runtime SVG clips or transforms. The dark connectors visible at a bent elbow or wrist are shaded SVG bearing surfaces underneath the recovered armor. There were no new physical raster derivatives and no image-generation prompts for this module.

- Body space is 1086 × 1448. Project a source coordinate with x = 768 + .48 · (sourceX − 543), y = 177 + .48 · sourceY at rest. Neck (543,535), headWidth 555, visible seat (543,900), waist hinge (543,770). Head installer receives a group inside the waist/seat transforms.
- Left shoulder (395,582), elbow (281,724), wrist (325,819), hand grip (356,867), middle fingertip (366,898). Right shoulder (689,582), elbow (803,724), wrist (776,819), hand grip (743,867), middle fingertip (732,898). Side names mean viewer side.
- `setPose()` accepts partial updates. Shoulder/elbow/wrist values are clockwise screen degrees, lean −10…10 degrees, recline 0…18 degrees and chair travel −180…180 scene pixels in `shiftX`. Recline foreshortens chair upholstery and upper robot around the seated contact, keeping the base planted. Horizontal travel rolls the complete chair and rider.
- `armDepth` changes both arms; `leftArmDepth` and `rightArmDepth` override per side, each accepting front or behind. A numeric-only update keeps the prior depth. Each chain remains a single element and changes parent only when crossing the desk depth.
- `getAnchors()` returns the native neck and head width plus sceneNeck, seat and left/right shoulder, elbow, wrist, grip and fingertip coordinates in the 1536 × 865 fixed view. Each point uses its current transform chain. At rest the grips land at (678.24,593.16) and (864,593.16).
- Chair native space is 1672 × 941. Horizontal center 836; seat surface y634, support hinge y720; source scale in room .744. Lower base/wheels and upper upholstery are separate runtime clips of the same chair. Head agent supplies the face/head as a separate controller.

## Checkpoint 3 — contact and rendering review

Used the real scene, rig and head modules in a small local SVG DOM harness, native DOMMatrix calculations and the installed Sharp/librsvg renderer. No browser installation or external access. The Chromium launcher exists, but its binary at /usr/lib/chromium/chromium is absent. These snapshots cover static assembled states. Interactive browser, continuous handoffs and event semantics require the integration-stage checks.

| Inspected state | Pose values differing from default | Visible result / room contact |
| --- | --- | --- |
| Rest | all zero; front neutral | Neck meets collar, shells overlap at shoulder hardware, both hands rest over the desk. |
| Work | lean −2; left S/E/W −35.8/41.5/−0.5; right 9/−4/4; working head | Left grip (724.10,616.99); nib (708,648) at 117° puts the shaft under the left hand. |
| Read / think | shiftX −68, lean −2; left −1.4/−84.1/−5.4; right shoulder −5, elbow 4; thinking head | Left grip (644.01,495.04), raised page center (675,476) with −12° rotation and .9 scale. Neck and hand remain attached. |
| Recline | recline 18, lean 4; left shoulder 12, elbow −12; right shoulder −12, elbow 12; sleepy front | Upholstery and torso settle under a fixed base; the head follows the recline. |
| Take from printer | shiftX −180, lean −8; left 25/50/5; left head | Left grip (381.80,574.84), fingertip (369.13,584.00) contact the sheet centered (364,577). Preserve center-minus-grip offset (−17.80,+2.16) when support switches to the hand. |
| Review | shiftX 165, lean 3; right 16.9/−22.9/−9.6; right head | Grip (1014.97,615.02) and fingertip (1013.06,630.70) meet a sheet centered (1033,637) at the upper edge of the tray before settling. |
| Outlet | shiftX 180, lean 8; right −95.7/47/6.5; right head | Right grip (1120.02,486.03) reaches the passing object's edge at the outlet saddle centered (1134,480). |

The close-up pass rendered 200–240 room pixels at 660 display pixels for the outlet shoulder, reading elbow, writing elbow and printer arm. It exposed thin triangles at bent elbow cuts. Refined the upper shell's rounded endpoint and shaded the supporting bearing; another close-up pass confirmed continuous joints. The seated torso and chair are behind the photographic desk at all four poses. The independent head reviewer verified mixed desk depth, side reversal, global reset and no repeated arm element.

Run `node --check --input-type=module < prototype/pixel-rig.js` from Agent Visualizer to repeat the syntax check. For repeatable visual comparison, mount the three ES modules against their local assets in scene/rig/head order as specified by their API, apply the table's pose values, and inspect the close-up viewBoxes: outlet 940 393 210 155; reading 490 423 240 169; working 635 477 200 160; intake 326 415 240 180. Restore full 0 0 1536 865 for contact review.

The source hands are open. Joint motion supports wrist placement and contact, but finger closure, writing-tool grip changes and out-of-plane twisting need additional renders. The lower completed tray at y752 is beyond seated fingertip reach; hand support ends at the nearer desktop. Remaining in-chair rotation/reach is a front-view approximation, not a skinned 3D model.

## Source identity

- pixel-armless-body-with-head.jpeg — SHA-256 `3604581b82be629799e0c212685472a920ffa1a3b24e224378cca194d649e9df`
- pixel-arm-viewer-left.png — SHA-256 `3d4e5c65d9d708cd02d3375abcb791d6091858de30369924947010a850e242ad`
- pixel-arm-viewer-right.png — SHA-256 `ca3bcd08ff47c57b3fb74ac4013757015d201f7ae9b37cb54dd2289236261793`
- shared-chair-brown-brass.png — SHA-256 `4de5eed93e13c081d090036dc3629d4e2ae0e2a61b3a5bdc528162d758eacd31`
- Implemented module — SHA-256 `f3a2c99cb9c3d554d37577bad5c5b90accea2cac1af8b81398b4123d32a638d5`

## Independent desktop integration review

Inspected the actual 1348 × 1045 Chrome screenshot `pixel-working-browser.jpg` and the staged controls after the root team ran the complete local sample. Pixel's working head stays on the collar, the shoulders and forearms remain connected, and the foreground desk hides the lower body at its back edge. Both tube mouths and both physical signs are clear. One sheet remains in the review tray while the visible status and text counter strip report delivery confirmed, received 1, completed 1 and needs review 1. The separate scripted-sample explanation and pose controls support the intended scope of this prototype. On this desktop capture, diagonal arrows adjacent to Left, Right and Move the arms display as missing-glyph boxes, and the play icon renders as a colored emoji tile. Reported those font-dependent decorations to the UI owner. The room's small hardware counters have readable HTML duplicates. This desktop capture does not exercise phone layout or demonstrate finger closure or capsule preparation.

Final visual retest: inspected the corrected `pixel-working-browser-final.jpg`, `pixel-narrow-browser.jpg`, `pixel-narrow-controls-browser.jpg` and `pixel-status-without-art-browser.jpg`. The decorative glyph defect is resolved. Both 390 × 844 captures contain the scene and controls within the viewport; the right-shoulder slider has a visible keyboard focus indicator. In the hidden-art capture the robot, bearings and chair disappear while the review paper remains, matching the text counters (received 1, completed 0, needs review 1). Accepted the Pixel / bright-room scripted prototype for the reviewed scope. Full finger closure and capsule preparation, dark-room registration and live runtime integration remain open.
