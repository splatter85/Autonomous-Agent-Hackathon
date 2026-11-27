# Current visualizer mechanics — workflow, layers and indicators

**Owner-directed design, November 27, 2026.** This is the primary mechanics reference for the visualizer. It incorporates the later intake-printer, head/eye, facial-expression, turned-head, counter and role-sign decisions. It supersedes earlier descriptions of the robot opening the incoming capsule by hand, a chair armrest in front of the robot, and mandatory masks for every robot arm pose. The outgoing tube, persistent review pile, two rooms and four selected characters remain.

## What the viewer sees

One selected robot sits at a shared desk in either the warm study or bright studio. A left pneumatic tube feeds a small printer-like terminal labeled **INTAKE**, with a status lamp and a paper output tray. The worker takes paper from that tray. The active writing area occupies the middle of the desk, the review pile sits within reach on the right, and the outgoing tube sends actual dispatched results away. A separate local-result rest can hold completed work whose destination is not yet known.

The headshot picker changes the robot; a separate room picker changes the setting. **Received** sits at the top left by the intake tube; **Completed** sits at the top right. **Needs review** sits above the physical review pile. Two separate signs above the worker are blank and unlit when inactive. They glow and display **DIRECTOR** or **CONTINUITY** while the corresponding role is observed active. Both can be lit at the same time.

## Work entering and leaving

1. **Arrival.** Newly received work travels down the left tube into INTAKE. The ordinary intake cycle turns on the green lamp and makes the work sheet available on the output tray. The robot does not open this incoming capsule: the printer-like terminal is the visible intake mechanism.
2. **Ordinary work.** The robot takes an available normal sheet from the intake tray, brings it into view, reads it, puts it in the working area and writes or performs the source-reported activity. The face or optic can look between intake, page and tools. The paper remains one object through pickup and set-down.
3. **Flagged intake.** An item reported as flagged for review makes INTAKE show a red lamp. With that review route established, its sheet goes from the intake tray directly to the review pile, with no intervening work or success celebration. The robot deposits it and the pile visibly grows. A red light is accompanied by a readable status; color alone is not the explanation.
4. **Local completion.** A source-confirmed completed result increments the Completed total under the source’s counting rules. If it is not yet sent, its paper can rest in the separate local-result area. Completion is not an outbound event.
5. **Send.** When actual dispatch is observed, the robot prepares the result and loads it into the right tube’s capsule or sending saddle, then releases it. It travels along the right tube and exits. A newly observed authoritative delivery can establish that transfer when the source supplies no separate dispatch and the visualizer has not already shown it.
6. **Later review.** Work explicitly held for review after processing can also go to the pile. A safe result and a retained review note are distinct documents when the source establishes both: send only the result and keep the unresolved note in the pile. The ordinary flagged intake sheet still follows the direct-to-review route.

The visualizer reflects actual intake flags and dispositions. It does not decide that a document is safe, invent a confidence score, or change the roles’ contracts. If the runtime exposes a flag but cannot establish review-queue membership or routing, show the flag and the known paper position; do not silently add an unsupported pending item. The build must identify the actual source facts supporting the intended direct-to-review behavior.

The intake lamp follows the current intake item or source-reported intake activity. With several arrivals, a flagged item must not be visually cleared by a different normal arrival; associate each sheet and lamp state with the item being shown. An idle terminal can have an unlit lamp. An unavailable intake feed gets a readable unavailable status rather than an invented green result.

## Counters and the review pile

| Display | Position | Meaning |
| --- | --- | --- |
| **Received** | Top left, by the intake tube | Distinct incoming work items accepted within the displayed source/run scope; not capsule animation loops, sheets printed or reconnect notifications |
| **Completed** | Top right | Distinct successfully completed work items in that scope; not attempted work, dispatches, approvals or items merely filed for review |
| **Needs review** | Above the physical review pile | Current unresolved review entries in the displayed queue scope, including retained notes for otherwise completed work |

Use the source’s existing authoritative totals where available. Otherwise count only unique observed items with adequate source history and show the scope and limitation. A known empty total is zero; unknown data is not zero. Use the same declared scope for Received and Completed. The review queue can have a broader persistent scope if that is how the entry works; label it clearly rather than forcing the three numbers to add up. These figures need not sum to a single total: a completed result may have an unresolved note.

Show separate paper edges as the first pending entries arrive. The proposed art cap is eight visible edge layers, then a bounded full-looking stack with an exact count above it. Adding or removing an entry changes the count even when the visual height is capped. Approval, reassignment or beginning rework does not remove a sheet that the source still lists as unresolved. Explicit closure/removal, or a complete authoritative queue snapshot establishing its absence, does.

The pile remains while the worker starts other jobs or idles. Initial attachment and reconnect reconstruct the current pile and counters directly, without replaying old arrivals, deposits or departures. Repeated live observations cannot eject another sheet, file it twice or replay a dispatch. Appearance changes cannot change any total. A review entry’s details may open through the existing read-only queue view; looking at it does not remove its sheet.

## How the scene is drawn

All layers share one fixed camera and coordinate system. Room changes preserve the desk, intake tray, review stack footprint, outgoing saddle and both tube paths. Maintain the same seated contact and physical prop positions across appearances.

| Relative depth or group | Contents and behavior |
| --- | --- |
| Background | Room architecture and decoration; no baked worker or chair in the movable scene’s base |
| Chair | Entire separate chair, including both armrests, behind the robot; it can move with the supported seat pose |
| Seated body and rear arms | Humanoid torso/hips/legs, separate head, and any arm currently behind the desk; Atlas’s low sphere and optic assembly take the body’s place |
| Fixed workstation | Desk surface/front lip, INTAKE housing and tray, stationery supports, review tray, outgoing saddle and applicable fixed depth surfaces |
| Foreground arms and held objects | Each arm independently appears in front of the desk while reaching or working; hands and gripped paper/pen/capsule travel with that arm until release to another support |
| Near tube and tray surfaces | Appropriate fixed rim/glass/tray-front occlusion where capsules and paper travel inside or behind those surfaces |
| Indicators | INTAKE lamp, the two role-sign labels/glow and the three counter labels; these remain legible and derive from actual observations |

The robot is assembled from a body, a head where applicable, and separate viewer-left and viewer-right arm groups. Each arm stays connected at its shoulder. It can include elbow, wrist and finger articulation when those assets exist. Use its authored pose to decide whether it draws in front of or behind the desk. Change draw order at a natural clearance point so it does not pop through the edge. Draw the arm once; there is no need for a custom arm mask by default. Add a local mask only if a specific assembled crossing cannot be represented cleanly by the simple ordering.

A static whole-arm cutout supports limited whole-chain transforms. It does not supply an elbow bend, a wrist turn, a convincing changing grip or a full 3D arm. Those need articulated pieces, matched poses or a rig. A pen or sheet has one physical owner/support at a time: hand while gripped, desktop/tray while released.

## Head, chair and Atlas

**Humanoid heads.** Aureus, Pixel and Nexus have independent head layers attached at the neck. They can look toward intake, the writing page, review pile, outgoing tube or a lit role sign. A neutral cutout permits modest tilts; convincing turns and downward looks need angled views or a rig. Keep the head’s anchor with the moving torso. A square selector portrait is separate from a head asset registered to the scene canvas.

**Pixel and Nexus head views — owner decision.** Each gets a front view, a slight viewer-left turn toward INTAKE, and a slight viewer-right turn toward the outgoing tube. The side views are neutral; no emotion variants are required on those views. A proposed 15–20 degree turn is a starting point to assess visually, not a locked measurement. Keep the same neck attachment, head scale, camera and lighting in all three views. Do not rotate or slide the shoulders, seated body or chair to fake a head turn. A pre-rendered turned view supplies the changed perspective that rotating a flat front sprite cannot.

**Front facial expression layers — owner decision.** Pixel changes its eyes. Nexus changes its eyes and mouth together. Facial artwork is a child of the head and follows its movement. Pixel needs a clean dark visor base with the old eyes removed, a matched pair of cyan eye shapes, and the visor's highlights/reflections above that pair where the assets support that split. Nexus needs a clean base plus registered expression artwork; prefer a coordinated eyes/lids/mouth face patch with matching shading over independently floating stickers. Existing baked-in eyes or mouths must not remain visible underneath replacement features.

The initial proposed front expression set is neutral, focused, curious, pleased, concerned, sleepy and wake. Blink and small gaze movements can accompany a compatible expression. These are visual performances, not claims of model feelings, hidden reasoning or a successful outcome. A smile after completion requires actual completion; sleepy behavior occurs only during confirmed idle. When changing to a turned head, settle to neutral and hide the front expression overlays, then show the neutral turned view. Restore the front head before using expressive overlays again. This deliberately avoids an expression-by-angle asset matrix. See [FACIAL_EXPRESSIONS.md](FACIAL_EXPRESSIONS.md) for production details and angle prompts.

**Chair movement.** The seat supports the robot’s pelvis, or Atlas’s fitted support/cradle. A shared seat anchor carries the robot through a compatible recline, small swivel or seated shift. The torso, head and arms retain their own movement. Keep the chair base planted during back/seat motion. Return to the verified working reach before taking a sheet unless the reach is already qualified from the current pose. The chair always remains behind the robot, including its armrests.

**Atlas’s low pose.** Atlas is a low seated spherical body, not a humanoid with an added round head. Preserve its long mechanical arms hanging and reaching above/over the desk, as in the selected reference. Seat the sphere low enough to read correctly while keeping its central eye opening visible above the desk edge. Use a fitted support if needed. The earlier chat reported a taller seated concept, but its file has not been recovered; it would still need low-posture and limb-clearance checks if found.

**Atlas’s eye.** Move one blue optic/iris inside the shell’s existing opening. Its local drawing order is dark recessed backing, moving optic, then the stationary opaque aperture rim/shell. Keep the optic within that opening and preserve the dark recess when it looks sideways. The shell remains at its low seat while the eye looks at work. Do not expose the room through the eye hole, add a humanoid neck, or let the blue optic slide outside its rim.

## Director and Continuity signs

The two physical sign panels sit above the worker without covering the tallest head or either tube path. Each is independently blank and unlit when its role is known inactive. A source-reported active Director lights its panel and displays DIRECTOR; active Continuity does the same with CONTINUITY. Both may be active together. When the source reports the role inactive, its text clears and glow settles off.

These are indicators of the existing roles, not new agents or control buttons. They do not award new duties, wake a role, or infer supervision from elapsed time. Reconnect restores current role status without replaying old activations. When role activity is unavailable, keep that limitation explicit in the visible and accessible status rather than treating a blank panel as proof of inactivity. Retain readable role text without glow/motion in reduced-motion mode.

## Continuity, defaults and implementation handoff

The weighted idle repertoire remains patient sitting, relaxing, pen play, doze and wake for every robot. Actual new work interrupts it. Work, waiting, failure, owner stop and unavailable status stay distinct. Head and eye gaze can add personality without reporting hidden reasoning or invented agent activity.

Robot and room changes preserve the current intake item, lamp state, paper supports, review membership, totals, role-sign state and in-flight capsules. Use a compatible pose or the next supported transfer point for character changes. A scene with one arm in front and one behind is valid. A room swap must not reset either arm’s depth.

Start the fresh builder at this document, then the scene, motion, asset register and staged prompts. The current repository contains the seven registered reference/concept rasters and design text, not the implemented intake workflow, counters, role indicators or animation runtime. Later chat-reported cutouts remain unrecovered as recorded in [RECOVERY_STATUS_20261127.md](RECOVERY_STATUS_20261127.md). The builder must connect these mechanics to the actual contest entry’s observations and verify the assembled scene. Source truth, accessible labels and a usable fallback remain present even while production motion is incomplete.
