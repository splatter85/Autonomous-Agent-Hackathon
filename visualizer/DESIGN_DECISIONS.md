# Design decisions and proposed defaults

These notes preserve the request and the reasons for the design. They are local to the visualizer. Names, geometry values and timing suggestions below are proposals unless identified as the user’s decisions.

## User decisions

| Decision | Why it matters to the build |
| --- | --- |
| Cinematic, detailed CG quality; EVE was a quality reference, not a required shape | Preserve varied anatomy, colors and materials instead of making four copies of one white robot |
| Use the four selected image references | Keep the gold humanoid, compact white expressive robot, realistic translucent humanoid and spherical mechanical robot distinct |
| Every robot sits at the same desk | The spherical robot needs a supported seat or cradle; it cannot simply float behind the desktop |
| Work arrives left, gets read and worked on, and leaves right when sent | Both entire tube paths and the handoff points are functional parts of the composition |
| Multiple idle behaviors: patient sitting, relaxing, pen play, doze and wake | Give each robot all these behaviors with varied timing, rather than assigning one permanent idle loop to each |
| Circular current-headshot picker expands other circular portraits | Character selection should feel like a familiar profile picker |
| Keep both rooms and allow the user to choose | Robot and environment choices are independent; there are eight combinations |
| Everything touched, and messages traveling through tubes, physically matches between rooms | Reuse shared geometry and motion coordinates; changing backgrounds cannot move a tube beneath an airborne capsule |
| Work needing review goes onto a visible pile and papers accumulate | Backlog is a persistent part of the desk, independent of current worker activity |
| Chair is a separate movable layer behind the robot, including its armrests | A shared seat anchor carries the robot during a seated shift or recline while its head and arms remain independently articulated |
| Detach the arm artwork and draw each arm behind or in front of the desk | The body remains seated behind the desk; the pose determines each arm’s draw order without requiring bespoke arm masks |
| Separate the humanoid heads; move Atlas’s optic inside its low seated sphere | Heads and gaze move without dragging the torso, chair or desk; Atlas retains its different anatomy |
| Give Pixel expressions through its eyes, and Nexus through eyes and mouth | Render front facial features as registered head-local layers or coordinated face patches over a clean base |
| Give Pixel and Nexus slight left and right head views, without emotions on those views | They can look toward intake and outgoing work without multiplying every expression across all angles |
| End the left tube in an INTAKE printer with a paper tray; green for normal work, red for source-flagged review work | Ordinary paper goes to the working area; explicitly routed flagged paper goes straight to the review pile |
| Place Received at top left by intake, Completed at top right, Needs review above its pile | Keep incoming, completed and unresolved totals readable next to their visual meaning |
| Add two blank signs above the worker that glow DIRECTOR or CONTINUITY when those roles activate | Show the existing roles independently without adding duties or inventing activity |
| Prepare durable art, design and implementation prompts for the contest | This deliverable gives a fresh builder enough context; the official build window is now open, so its timing is no longer a reason to defer fresh implementation |

The review-pile addition, in Rick’s words: “we also have a review pile … a worker will either put done work in the other tube to send off or put it in the review pile if it’s sketchy … see the papers pile up as things get added.”

Earlier contest direction also permits completing the safe requested work, sending it and retaining a review note for the bad portion. The visualizer supports that case with distinct result and note props. It does not replace that behavior with an exclusive whole-task state.

The later layering direction supersedes the initial foreground-chair-armrest and mandatory-arm-mask ideas: “the forearm rest shouldn’t appear in front of the robot,” then “we don’t need arm masks if the arms are detached. We could either render them in front or behind the table.” Each arm stays attached at its shoulder; a held prop follows that hand until supported elsewhere. Any local mask is an optional fix for a demonstrated partial crossing, not the baseline plan.

The later facial direction is explicit: Pixel uses different eyes; Nexus uses eyes and mouth changes. Rick then asked for slight left and right head views for both, to look at incoming and outgoing work, with no emotions needed on those views. The default production plan is three angle views per character, expression variants on the front only. These are saved requirements, not optional polish to silently omit.

[WORKFLOW_AND_RENDERING.md](WORKFLOW_AND_RENDERING.md) is the primary mechanics reference when an earlier concept illustration differs. [FACIAL_EXPRESSIONS.md](FACIAL_EXPRESSIONS.md) carries the exact facial and turned-head production plan. [CONTEST_TIMING.md](CONTEST_TIMING.md) records the official window and what has actually been established about this packet.

## Cast and starting appearance

| Working name | Selected reference | Proposed performance |
| --- | --- | --- |
| Aureus | [Gold humanoid](references/robot-aureus-reference.png) | Proper and meticulous; squares papers, economical pen movements |
| Pixel | [Compact white robot](references/robot-pixel-reference.jpeg) | Friendly and expressive; readable cyan eyes, gentle pen play |
| Nexus | [Translucent humanoid](references/robot-nexus-reference.jpeg) | Composed; natural gaze, subtle weight shifts and fine hand movements |
| Atlas | [Spherical mechanical robot](references/robot-atlas-reference.png) | Curious; optic leads attention, long limbs fold into a supported seated pose |

**Proposed default: Pixel in the warm study.** The supplied Pixel reference already shows a seated desk worker and gives us a useful smallest-reach test. Aureus, Nexus and Atlas remain equally selectable. The names are convenient working labels and do not assert that a recognizable reference is an original or cleared release design.

## Room treatments

**Warm study:** dark teal walls, walnut, brass, leather and warm ambient light. **Bright studio:** pale oak or ivory surfaces, brushed light metal, light upholstery, greenery and daylight. These are two finishes around one action set. Neutral frontal key lighting helps reuse the same character passes; room-colored bounce, shadows or reflections may still need separate passes or rerenders.

The headshot menu opens the other three robots. A separately labeled **Random** option can choose a robot at startup; an optional **Rotate while idle** preference may change robots only at a settled confirmed-idle boundary. Manual choice turns automatic rotation off until explicitly re-enabled. Idle-behavior randomization continues independently. No picker implies that the underlying model, agent or task has changed. These random-appearance options are proposed additions, not requirements for the first working slice.

## Activity differentiators

Use these gestures only when the runtime reports the corresponding activity. Keep the source’s factual text alongside them. When the source only says Working, show a modest writing loop rather than inventing a more specific task.

| Observed activity | Candidate differentiation |
| --- | --- |
| Reading or intake | Lift and scan a page; gaze follows text |
| Writing | Pen strokes with pauses and page glances |
| Coding or editing | Type at a shared keyboard, look to a small monitor |
| Research | Consult a reference book or monitor |
| Planning | Hold the pen, inspect the same page, restrained thinking pose |
| Testing or verification | Compare sheets or inspect a result; no passing stamp before a real pass |
| Communication or consultation | A small terminal lights on a reported message |
| Review routing | Square the review sheet and lower it onto the persistent stack |
| Waiting | Hands parked, attentive posture and factual reason |
| Failed, stopped, or unavailable | Stable pose with distinct text; none becomes idle merely with time |

The core includes receive, read, write/work, local finish, review deposit and actual send, plus the requested idles. Books, coffee sipping, elaborate testing props, advisory terminals, a Continuity drone, clocks, day/night changes and future environments are expansion ideas. Their absence does not change the core status vocabulary. Keep the main desk uncluttered first.

## Scope choices and tradeoffs

1. **One shared set before eight polished looks.** Reach and tube alignment are the expensive problems to discover late. Fit Pixel’s shortest reach and Atlas’s broad limb envelope before locking the room art.
2. **Separate queue truth from the character performance.** New data updates text and count immediately; an animation may settle its prop at the next safe contact. Fast events can skip decorative beats without inventing work or losing the backlog.
3. **Count unresolved review entries, not paper pages.** The stack is a metaphor for items needing attention. Show approximately eight readable sheet edges at most, then keep the silhouette bounded and the total exact. Eight and the two-centimeter stack suggestion are art defaults to validate at display size.
4. **Keep results distinct from review notes.** A locally finished result can rest near the active work area until its destination is known. Neither completion nor approval alone proves that it was sent. A retained note can outlive a successful dispatch.
5. **Use a small motion library well.** Each action has a stable start and end contact. Timings and weights can vary by robot; shared endpoints let interruptions and character swaps work. The earlier sixty-motion idea is a capacity sketch, not evidence that sixty clips exist.
6. **Make art quality visible in the handoff.** References and the new concept image are useful inputs. The prior chat reported newer room, chair and character cutouts, but their files were not located in the recovery check. They remain recovery candidates, not available or fitted production assets; see [RECOVERY_STATUS_20261127.md](RECOVERY_STATUS_20261127.md). Final desk/tube passes, fitted articulation, continuous clips and the rest of the portrait set are still to be made. Do not describe generated frames as a rig or a fully animated deliverable.
7. **Keep the operational display readable.** Text labels, exact review count, keyboard access, responsive controls and reduced motion remain usable if the art fails to load. The visualizer is optional presentation around the actual agent’s existing behavior.

## Chosen direction, open implementation facts

The shared workstation, cast, two rooms, selector behavior and review route are settled design requirements. Final centimeter measurements, camera lens, motion encoding, performance budget and adapter fields depend on the actual assets and contest checkout. Those are builder decisions to record after inspection, not reasons to ask the owner to design the renderer. Any missing source fact remains missing rather than being replaced with a timer or invented confidence score.
