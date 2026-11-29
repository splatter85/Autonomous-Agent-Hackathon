# Package F1 · Animation Lab event inventory

The rehearsal catalog in [test-studio-catalog.mjs](../test-studio-catalog.mjs) is the machine-readable inventory. It defines 227 selections in nine modules. Of these, 200 name a rehearsal action and 27 describe effects to observe in their owning sequence or under a real source prerequisite. A sequence can contain many physical beats. Its listed beats do not increase the number of launchable selections.

## Finding a case

| Module | Selections | Rehearsal actions | What to look for |
| --- | ---: | ---: | --- |
| Work cycles | 15 | 9 | Four outcomes, extended writing, overlapping intake, Director, Continuity and review resolution. Cast-specific routing, mechanisms and counters follow the owning cycle. |
| Receiving | 16 | 14 | Twelve named physical deliveries, an email transfer and the neutral unknown route. The worker acknowledgment and source-admission policy have their own inventory entries. |
| Worker behavior | 27 | 19 | Idle beats, three ways to wake, seven awareness selections and two life reactions. Reading inspections, gaze tracking, micro-acting and cast rotation have explicit observation conditions. |
| Office life | 22 | 19 | Six celebrations, walking and rolling colleagues, the copier and birthday scenes, vehicles, two desk props, maintenance and four story variations. |
| Outside the window | 8 | 8 | Two events for each of the four rooms. |
| Room and equipment | 37 | 35 | Six time settings, seven weather settings, four rooms, six finishes and twelve machine or pipe settings. Sun, stars, dust and fallback motes are continuous layers. |
| Sound | 54 | 49 | Each synthesized workshop cue, including roles, receiving, voices and motifs. The five additional entries cover beds, the DJ, transitions and punctuation. |
| Camera | 8 | 7 | Writing, three desk cases, both receiving routes and an exterior event. A separate entry describes the wide resting view and interruptions. |
| Manual poses | 40 | 40 | Four presets, five head views, ten expressions, five gaze directions, blink, nine numeric channels and six arm-depth choices. Numeric entries demonstrate a labeled value within the documented manual range. |

Every row has a stable ID, a module ID, a display label, an action with arguments when available, descriptive phases, prerequisites and a source locator. The catalog imports the existing courier, room event, equipment, sound and environment choices. No example character, sound or future Package F story has been added to a production choice list. The four main cast IDs remain `pixel`, `nexus`, `atlas` and `aureus` (Pixel, Sonny, Atlas and C-3PO).

## Work and receiving

Dispatch runs intake, pickup, reading, writing, stamping, carrier retrieval, uncapping, rolling, insertion, recapping, seating and departure. A separate delivery confirmation follows the departure. The local outcome places the completed paper in its holding area. Flagged intake goes directly to review and never writes or dispatches a result. A split outcome retains a separately stamped review note and sends the result. Physical review slips, actor-held objects, paper deformation and ink remain with their existing owners. An extended sample repeats the thinking and writing passage eight times. Pixel and Sonny take the intake sheet with the right hand. Atlas and C-3PO use their qualified left-hand routes. Inspection rotates through tilt, closer and flatten according to cast and cycle; pen adjustment occurs after acquisition with the nib clear. [Work cycle](../app.js) · [Inspection and maintenance](../desk-gestures.mjs) · [Mechanical effects](../mechanical-polish.mjs)

| Courier | Ordinary | Playful A | Playful B |
| --- | --- | --- | --- |
| Bolt | Neat loading | Dealer slide | Impatient double tap |
| Reginald | Two-handed insertion and nod | Straighten the sheet | Wipe the feeder |
| Tank | Firm insertion | A very heavy sheet | Delicate two-finger grip |
| Zip | Rookie trot | Stumble and catch | Forgot the delivery |

A physical delivery enters, carries, inserts, makes contact, releases to the rollers, turns and exits. Per-variant acting beats appear with their delivery entry. Email goes through the tube and hatch before the mechanical gripper transfers the sheet to the feeder and scan. Unknown route visibly reports neutral status and leaves the actor, paper and travel unassigned. The receipt queue deduplicates stable occurrences, coalesces excess visual arrivals and preserves the observed work counts. A fixture receipt retains fixture provenance. Reads of an initial settled cut or saved file do not initiate a delivery. [Courier routines](../receiving-couriers.mjs) · [Email and delivery coordinator](../receiving-delivery.mjs) · [Admission](../receiving-arrivals.mjs)

## Worker and office

Idle starts from a settled cast-specific pose, with quiet gaze, blinking, wrist motion and relaxation. The hand-supported rest uses Pixel and Sonny’s chin or cheek and Atlas’s registered hand rest. C-3PO has no chin-rest or expressive arrival/blocked reaction. The free pen reaches, lifts, taps and returns. Sleep eases in, holds, then wakes spontaneously, to an alarm or to a bird. Reduced motion, occupied hands and unavailable idle evidence govern the normal sequence. The rehearsal runs against its own display context. Waiting glances require a genuinely current, non-fixture waiting item. Music nodding follows repeated low-frequency attacks measured from actual soundtrack playback, without requiring BPM tags. It applies to current quiet idle and safe head-down work across all four Worker designs; Atlas moves its optic. The working movement is smaller. Higher-priority choreography, manual posing, reduced motion, mute, pause, hiding, and stale or unknown activity suppress it; the isolated studio stays silent. [Idle performance](../c18-idle.mjs) · [Idle postures](../personality.js) · [Awareness](../awareness.js) · [Micro-acting](../polish.mjs)

Approval, party hat, popper, blower, fireworks and the fictional desk pop are distinct authored celebrations. Hat use follows reachable head and hand contact for the selected cast. The two passing colleagues use the same wave/response choreography with different locomotion and greeting voices. Copier coffee stages two sips. The birthday group brings the cake and table, raises the banner, gathers, takes the scene down and leaves. The cleaner departs, sweeps, turns, returns and docks. The delivery cart enters, stops, chimes and leaves. [Celebrations and office scenes](../living-workshop.mjs) · [Passing colleague](../colleague-exchange.mjs) · [Vehicles](../office-vehicles.mjs)

In the standard viewer, the spinning top and held rubber duck respond to a tap at their existing play or inspection stages. The studio catalogs this interaction for reference. Both have storage retrieval and safe stow. The duck comedy has two timings and cast-dependent responses. Pixel squeezes twice and C-3PO aborts the retry. The cart’s first story creeps, hesitates and reverses. The repeat story stops farther along its path and reverses without the creep. Wrist maintenance raises, checks and lowers the hand. Starting a normal preview does not unlock a discovery. F4 adds the original supporting colleagues Lark, Spool and Pip, with a Spool service variant at the fourth birthday station. Their plated silhouettes, distinct optics and walking or wheeled locomotion share simpler grippers than the Worker. F5 improves copier form, visible cup-to-mouth placement and unobstructed birthday banner grips. [Desk props](../desk-props.mjs) · [Comedy variants](../office-comedy.mjs) · [Discovery policy](../entertainment-director.mjs)

## Environment, camera and sound

| Room | Authored exterior events | Weather choices |
| --- | --- | --- |
| Bright studio | Hot-air balloon, passing flock | Auto, clear, cloudy, rain, snow, storm, rainbow |
| Teal study | Drifting leaves, fireflies | Auto, clear, cloudy, rain, snow, storm |
| Orbit observatory | Satellite, shooting star | Auto, clear, high cloud veil |
| Glasshouse atelier | Butterfly, dragonfly | Auto, clear, cloudy, rain, snow, storm, rainbow |

The automatic day lasts eighteen minutes. Local time and dawn, daylight, sunset and night previews are separate controls. Daylight and cloud cover affect the sun, beams, stars, dust and rainbow. Lightning precedes thunder. A storm suppresses room surprises. The original intake and pipes coexist with the three Package E machine families and three pipe families. The two pipe axes are independent. Plate finishes (desk or tube) are separate from the receiving equipment choices. [Atmosphere](../atmosphere.mjs) · [Room and finish choices](../environment.js) · [Receiving equipment](../receiving-equipment.mjs)

Camera selections rehearse the actual underlying event. The writing composition starts with a landed nib. Character frames follow a raised wrist, a front-layer keepsake inspection or an eligible squeeze-story beat. Receiving needs a visible, camera-eligible transfer. Outside events use their room’s registered window frame. Trips enter, hold and return wide. Ordinary scheduling retains its initial wide interval, cooldown, priority and interruption guards. [Shot selection](../presentation-shots.mjs) · [Camera movement](../presentation-camera.mjs)

The sound catalog imports all 49 cue IDs, including four courier footsteps and three feeder voices. Identity selects one of four synthesized takes. Cast, room and materials shape applicable voices and resonances. Dry Director and Continuity cues keep their relative levels. Ambient room beds and wind, rain or snow follow the visible scene. The independent soundtrack uses calm, ramp and high energy groups, with sequential, fade and beat-aware handoffs when its music prerequisites are present. To audition a cue, enable Preview sound under Scene settings. Listening and fatigue acceptance remain separate. [Sound engine](../sound.js) · [Acoustics and punctuation](../character-audio-polish.mjs) · [DJ policy](../automatic-dj-core.mjs)

## Coverage checks

Run `node --test test-studio-catalog.test.mjs` from `visualizer/prototype`. The tests resolve every source locator, compare the option sets with their canonical owners, sample physical courier identity and contact, and compare manual controls with the application's HTML. Browser and native evidence belong to F2 qualification. This inventory alone does not demonstrate that an action rendered or that an audio cue was audible.
