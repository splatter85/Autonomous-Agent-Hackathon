# Facial expressions and head angles

Separate rendered facial elements work for both humanoids. Attach them to the head at fixed local coordinates so eyes, mouth and light move with the neck pivot. Pixel uses an emissive eye pair under the visor highlights. Nexus uses a coordinated render of its eyes, lids and mouth, with enough surrounding face to preserve shading and soft facial movement. Establish one clean front face before adding replacement features. Keep the head attached to the seated torso and leave arm motion and desk contact on their own paths.

## Front and neutral yaw views

| Head view | Pixel and Nexus production requirement |
| --- | --- |
| Front | Expression-ready head with a registered clean base and matched expression renders. Use frontal gaze changes and blink where supported. |
| Slight viewer-left | Neutral head looking toward the viewer-left incoming tube. One neutral view only. |
| Slight viewer-right | Neutral head looking toward the viewer-right outlet. One neutral view only. |

Use a modest true turn of the head. About 15–20 degrees from front is a starting proposal. Render all three from the same scene camera and apply the same seated-body transform. Retain the neck attachment, overall scale and materials while the perspective legitimately changes the visible portions of the face. Keep shoulder and seat placement fixed. Side views carry their own baked neutral features and do not need an expression library. Settle the front face into neutral before changing angles. Return to the neutral front before resuming front expressions or blink. A rigid front raster can tilt slightly in its own plane. Use rendered angle variants or a rig for yaw and convincing looking down. Use the separate downward-looking candidates below for working and thinking hard.

## Downward working and thinking-hard poses

Each humanoid has two separate downward head candidates. Both show a modest downward pitch and a visible lowered gaze. The thinking-hard variant increases the intensity. Pixel signals the change with cyan eyes alone and has no mouth. Nexus coordinates its brows, lids, cheeks and mouth across the frosted-silver face. Left and right turns remain neutral only.

The two Pixel down renders measure 1055 × 1491 and the Nexus pair measure 1025 × 1534. All four have real alpha. The requested placements were missed. Inspect stray alpha specks and pale edges on both dark and light room backgrounds, then align the necks to their seated bodies before testing a pose change.

## Pixel eyes and visor

1. Use a clean front head with the full black visor, edge, shell and side modules. Remove the existing cyan crescents and their local glow from the visor while retaining its black shape and material.
2. Author each expression as one matched pair of cyan emissive eye shapes in a registered visor-local area. Keep the display pixel texture, brightness range and optical depth consistent. Constrain eyes and their glow to the visor interior. Put the visor highlight and reflections above the emissive pair. Keep that pass fixed for a fixed head view and environment if available. When separate optical passes are unavailable, export a complete matched visor-interior patch for each expression, with the existing specular pattern included and the patch registered over the clean visor.
3. Drive gaze within that face plane as a matched shift of the pair. Preserve eye spacing and shape. The active gaze target can change independently of the current expression. Use a paired brief blink over the active pose and return to the same expression and gaze. Doze uses a separate held pair. At wake, reopen to neutral after the alert expression.

## Nexus eyes, lids and mouth

Prefer a single replacement patch per frontal expression that spans both eyes and lids, the brow region, cheeks, and mouth. Bake the same expression into all those regions together so their shading and movement agree. Hold stable the head outline, hairless crown, ears, nose bridge, neutral key light and neck joint. Register the patch perimeter on stable surface areas so the clean head base and the active facial render meet cleanly. Cover or remove the previous eyes and mouth completely. Preserve the frosted material and the metallic neck.

When the renderer supplies matched eye, lid and mouth plates, they can be composited separately under a single coordinated expression state. Provide clean socket and mouth backing so hidden source pupils and lips cannot show through. Let irises track a target within the visible sclera and lids. Let a temporary lid plate interrupt gaze for a blink while the mouth keeps its current expression. For prerendered face patches, select the compatible patch with its expression and the available gaze or blink variant. Do not drag a flat patch across the face to simulate eyeball movement. Use the limited frontal variant set the artist can register and validate. Keep color and reflections stable across expressions, especially on the pale cheeks and around the eyelids.

## Front expression set

| Appearance | Pixel eye pair | Nexus coordinated face |
| --- | --- | --- |
| Neutral | Two relaxed open cyan shapes | Relaxed open lids, steady gaze and a closed neutral mouth |
| Focused | Narrower paired shapes with a held aim | Slightly narrowed lids, gathered brow and lightly pressed lips |
| Curious | One subtly taller arch within an intentional matched pair | Slightly raised brow or lifted upper lid and lips gently parted |
| Happy | The reference's bright smiling crescents | Softer narrowed eyes, lifted cheek and restrained closed-mouth smile |
| Concerned | Inner corners lifted slightly, with reduced eye height | Inner brows lifted, attentive eyes and lightly tightened or downturned mouth corners |
| Sleepy | Both eyes gradually flatten or dim, then hold closed during doze | Heavier lids, soft closed mouth and a fully closed held doze |
| Wake | Brief matched open, brighter pair that settles to neutral | Lids open and brows lift briefly, with the mouth released before returning to neutral |

Each expression is one coordinated pairing. Gaze selects the direction while expression determines the shape and face movement. A blink closes the active pair or lids briefly and restores it. Sleepy and wake should follow the existing confirmed-idle and wake choreography. Facial cues are cosmetic and do not establish task outcome or review status.

Atlas keeps its sphere low and moves its single blue optic inside the existing dark recess behind the fixed aperture rim. Atlas needs no detached head or extending optic. Aureus can use restrained head and body pose cues. Its expression layers are optional.

## Reported candidate details and current availability

The earlier session reported a **1086 × 1448 RGBA** isolated front Pixel head at `generated_images/exec-84224be5-2b43-4359-9f69-5a3ea8cc862e.png`. Its reported alpha ≥128 bounds were x266–819 and y61–555 with both side modules, a short neck mount, baked eyes and visor highlights. The recovered **1254 × 1254 JPEG** selector portrait has baked happy eyes and a white background. The exact full-canvas isolated head remains unlocated.

The earlier **1026 × 1533 RGBA** seated Nexus cutout also remains unlocated. The restored whole-character Nexus JPEG shares its dimensions and has an opaque background. The original expression and turn batches remain unlocated. The new sheets, neutral yaw selections and down-pose pairs are recreations. The reviewed yaw selections are the corrected Pixel left and right, original Nexus left, and corrected Nexus right. Three first-pass studies remain available for comparison. Test all selections against the production neck pivot. The following historical briefs document the design intent. Consult the generation records for the current requests and results.

[Work session](WORK_SESSION_20261127.md) · [asset manifest](assets/ASSET_MANIFEST_20261127.json) · [recovered upload manifest](assets/recovered-20261127/recovered-assets-manifest-20261127.json) · [generation records](assets/generated-20261127/GENERATION_RECORDS_20261127.json)

## Image production requests

**First Pixel expression sheet**

> Use the attached isolated Pixel head as the exact likeness, camera and material reference. Create one 4-by-2 CG expression comparison sheet of the same frontal head. Keep every head the same size, crop, neck pivot, white shell seams, gold visor edge, black visor material, cyan side rings and visor highlight. Use the same neutral key and background across tiles. Top row, left to right, show relaxed neutral open eyes, narrowly focused eyes, a subtly asymmetric curious pair, and the reference's happy cyan crescents. Bottom row show concerned inward-tilted shapes, sleepy low or nearly closed eyes, brief wake with both eyes open, and a clean visor without eyes or cyan glow. Change the cyan eye pair only, keeping emission behind the same visor highlights. Preserve the display-pixel texture with restrained bloom. Keep all heads front-facing, individually separated, with no collage overlap, no printed labels, no mouth and no other characters. Deliver one comparison sheet for visual selection.

**First Nexus expression study**

> Use the attached selected Nexus reference and neutral seated render as the identity and material references. Create one 4-by-2 CG comparison sheet of the same frontal frosted humanoid head and upper neck, locked camera, fixed crop, matched key light and the same complete head outline in every tile. Keep the eyes as a matched pair and coordinate lids, subtle brow and cheek movement and mouth for each expression. Top row, left to right, show relaxed neutral lids and closed lips, narrowed focused lids and lightly pressed lips, one subtly lifted upper lid and lips gently parted for curiosity, and softened eyes with a restrained closed-mouth smile. Bottom row show concerned inner brows and tight mouth corners, sleepy lids and relaxed closed mouth, brief wake with lifted lids and an eased mouth, and a neutral blink with retained neutral mouth. Preserve its pale gray-blue irises, realistic optical highlights, frosted synthetic face and clean metallic neck. Keep expressions readable but restrained. Leave all tiles front-facing, separated and unlabeled. Deliver one comparison sheet for visual selection.

**Separate neutral left and right head views, one output per angle and character**

> Use the attached approved front **[Pixel / Nexus]** head as the identity, material, scale and neck-attachment reference. Render a single neutral head and its head-side neck connection on the same untrimmed **[1086 × 1448 / 1026 × 1533]** transparent canvas. Keep the scene camera and source neck pivot fixed. Rotate the head slightly in true yaw **[toward viewer-left intake / toward viewer-right outlet]**, about 15–20 degrees as a starting angle. Direct both eyes toward that side with a calm neutral expression. Keep the same feature geometry, scale, key light, specular character and optic color. Include the complete crown and chin with the original attachment height. Show the natural change in face and ear visibility from the turn. Clear the torso, shoulder, body, props, text and background. Deliver one neutral direction on the full source canvas.

The sheets establish expression choices. Author the selected production passes from one fixed head per character and inspect the neutral overlay first. Verify no duplicated features or halo, then compare same-position expression changes at display scale. Inspect gaze and blink with the previous expression restored, and each of the two head turns with fixed neck, torso and shoulder placement. Record the exact asset dimensions, angle, neck pivot and any visible seam before claiming registration or motion.
