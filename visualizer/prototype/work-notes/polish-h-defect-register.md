# Package H visual defect register

This register distinguishes confirmed rendering defects from bounded refinements and owner preferences. Evidence is actual Chromium raster capture on Windows Splatter, with full-resolution originals, motion recordings and source hashes in the linked receipts. Automated execution and coordinate checks are supporting evidence; visual acceptance requires an independent non-author review.

Baseline: published Package G checkpoint `327ab5bd100454d3134db104f2b3f60189351dbd`. Pickup `fb7ffdce9b70f725c30095f1104c3e2c07daec63` adds records without changing that runtime. The first repaired runtime `c0a8b4c15de4ae045a6a22e9582397a16da33ec5` covers D01-D03/R01 and Studio improvements. A later combined-work review opened D04. Checkpoint `1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9` includes the independently approved Pixel correction. Final runtime `4695b2e6895744a0e9a5e158784699aaacc813b8` additionally repairs the shared explicit-pose handoff D05. Each before/after run retains its actual source pin.

Severity: P1 prevents normal use; P2 is a visible quality or lifecycle defect in an ordinary supported path; P3 is a modest readability/refinement issue. A severity does not turn an artistic preference into a confirmed defect.

| ID | Classification / severity | Scope | Architectural reach | Disposition |
| --- | --- | --- | --- | --- |
| H-D01 | Confirmed / P2 | Night lighting on receiving equipment, rear fixtures, colleagues and papers | Shared lighting inheritance | Repaired; two independent rendered reviews passed |
| H-D02 | Confirmed / P2 | Party-popper release, flight, return and interruption on all Workers | Released effect ownership and teardown | Repaired; non-author still/motion approval |
| H-D03 | Confirmed / P2 | Automatic storm-to-rain boundary | Shared wet-weather envelope | Repaired; non-author continuous-render approval |
| H-D04 | Confirmed / P2 | Pixel thinking/front transitions under ordinary incoming work | Pixel head-view composition | Repaired; independent native and frozen rendered approval |
| H-D05 | Confirmed / P2 | Reset, explicit head-view selection and restarted work after a stopped blend | Shared explicit-pose ownership | Repaired; two non-author actual-render approvals and exact frozen readback |
| H-R01 | Reasonable refinement / P3 | Atlas named optic expressions and sleepy lid | Bounded cast-specific expression policy | Refined; non-author rendered approval |
| H-Q01 | Confirmed QA defects / P2 | Coverage routes, room labels, native takes, completion receipts | Reusable capture evidence contract | Corrected; independent execution, image and failure-probe review |

## H-D01 - Daytime equipment and rear actors inside a night room

**What looked wrong.** In all four rooms the wall, foreground Worker and desk dimmed at night, while added receiving equipment and rear office fixtures retained a conspicuously warm daytime paint. An arriving colleague or handoff sheet could therefore appear lit by a different scene.

**Reproduce.** Open the ordinary viewer or Studio on the baseline, enable atmosphere and office life, select each room, and choose Night. Inspect the intake body/pipe and copier. Trigger a walking courier and pause at the feeder handoff. The reusable route is `--event=environment.time-night --cast=pixel,nexus,atlas,aureus`, with each cast's ordinary room; the dedicated lighting harness also changes actual machine/pipe families.

**Before/after.** [Before Bright](../evidence/polish-h/before-office/lighting/bright-environment-time-night.jpg), [after Bright](../evidence/polish-h/after-office/lighting-matched/bright-environment-time-night.jpg); [before handoff](../evidence/polish-h/before-office/lighting/night-courier-contact.jpg), [after handoff](../evidence/polish-h/after-office/lighting-matched/night-courier-contact.jpg). The matched [before receipt](../evidence/polish-h/before-office/lighting/receipt.json) and [after receipt](../evidence/polish-h/after-office/lighting-matched/receipt.json) include the other rooms and exact payload hashes.

**Technical cause.** The original atmosphere filter boundary predated newer equipment and temporary office layers. Those nodes were outside the selected paint owners. Filtering both an ancestor and an already treated courier descendant would instead double-darken the actor.

**Correction.** [atmosphere.mjs](../atmosphere.mjs) applies the existing plate/cast filters through narrow SVG selectors while atmosphere is enabled. Direct rear-office children and newly mounted actors inherit the correct treatment. The implementation avoids double filtering and preserves illuminated status displays, readable eyes and counters. Disabling atmosphere restores the original paint through the same flag. It adds no observer or animation loop.

**Verification and author separation.** Office authored the correction. Worker and Entertainment inspected painted comparisons independently; the Worker [review](../evidence/polish-h/worker/office-independent-review.md) includes all rooms and the handoff. The exported cold H session rechecks actual night filters. [Office review](../evidence/polish-h/office-review.md) records coverage.

## H-D02 - Released confetti stayed attached to a lowering popper

**What looked wrong.** Thin, similarly shaped paper traces moved with the held tube after their supposed release. The flight lacked an independent physical origin, was hard to read against the rooms and retained visible fragments very late in recovery.

**Reproduce.** In the ordinary viewer, choose Party popper with each Worker. Follow one uninterrupted occurrence through raise, release near 1,360 ms, spread at 1,750/2,112 ms, fall at 2,400 ms, fade at 3,120 ms and recovery at 3,320 ms. Repeat while replacing it with a blower. The utility route is `--event=office.popper --cast=pixel,nexus,atlas,aureus --motion`.

**Before/after.** [Four-cast matched contact crops](../evidence/polish-h/entertainment/popper-comparison.jpg), [replacement sequence](../evidence/polish-h/entertainment/popper-interruption.jpg), and [decoded native films](../evidence/polish-h/entertainment/popper-native-filmstrip.jpg). [Entertainment archive index](../evidence/polish-h/entertainment/archive-index.json) pins original PNGs, WebMs, traces and the source-qualified before/after reports.

**Technical cause.** Released particles remained children of the Worker-owned prop group, so hand recovery also moved the supposed free-flight frame. The old effect's final opacity remained 0.14 at 3,392 ms.

**Correction.** [living-workshop.mjs](../living-workshop.mjs) stamps a finite room-space owner from the actual composed rim transform at release. Twelve outlined, varied paper pieces rise, drift, turn, fall and fade independently while the held tube returns. The same occurrence clears both owners on completion, replacement and interruption. Fade ends at normalized .92, or 3,128 ms of the 3,400 ms action. At 3,120 ms particles can still be mounted with near-zero opacity; the later recovery/Stop checks establish removal. No perpetual effect loop was added.

**Verification and author separation.** Entertainment authored the correction. Office independently inspected four-cast crops and replacements, and verified a fixed release origin while the tube traveled 81.07 stage units. The dedicated matched run retained 225 consecutive 16 ms samples per cast. Actual native films confirmed readable falling paper and a clear final desk. [Independent receipt](../evidence/polish-h/review-office/popper/receipt.json); [final Studio/motion review](../evidence/polish-h/studio-final-review/README.md).

## H-D03 - Rain disappeared between contiguous wet weather states

**What looked wrong.** Automatic storm-to-rain succession briefly faded the rain almost to zero and brightened the scene, even though the weather remained wet and the rain audio envelope stayed continuous.

**Reproduce.** Use automatic weather in Bright Studio and continuously advance across the storm-to-rain seam around 724,000 ms of room elapsed time (pixelPreview.getAtmosphere().roomElapsed). Capture at 723,928 and 724,088 ms without resetting the atmosphere. Study and Conservatory have different schedule offsets; Observatory has no storm. The dedicated [office review driver](../qa/polish-h-office-review.mjs) retains this source-clock route.

**Before/after.** [Before nine-frame seam](../evidence/polish-h/before-office/weather-seam/automatic-storm-to-rain.jpg), [after continuous seam](../evidence/polish-h/after-office/weather-seam/automatic-storm-to-rain.jpg), and [candidate receipt](../evidence/polish-h/after-office/weather-seam/receipt.json).

**Technical cause.** Generic weather-event strength applied separate entrance/exit fades to both adjacent events, while the existing rain-strength function already modeled their wet continuity.

**Correction.** [atmosphere.mjs](../atmosphere.mjs) reuses the continuous rain envelope for rain/storm paint and wet lighting. Peak stroke opacity at the two seam samples changes from approximately .00018/.00010 to .69000/.68997. Audio strength remains 1.00000/.99996. Dry clearing, cloud and snow transitions keep their authored fades.

**Verification and author separation.** Office authored the correction. Worker inspected the continuous painted seam independently and checked the other boundary policies. Focused atmosphere regression passed 9 checks; final consolidated tests cover it again. The fix improves the shared envelope rather than hiding one troublesome timestamp.

## H-D04 - Pixel briefly displayed two eye emitters during a head-view blend

**What looked wrong.** A queued intake attention change during ordinary writing briefly showed both the lower horizontal thinking emitters and upper circular front emitters inside each visor socket. Both directions reproduced. The duplicated contours were visible in actual 16 ms raster samples, not inferred from blend weights.

**Reproduce.** Start a local authored work cycle with Pixel. While considering with the pen clear, admit two additional assignments. Follow the intake attention front/thinking change at the recorded clock around 29,104-29,120 ms and 29,408-29,456 ms. The [combined-session driver](../qa/polish-h-session-review.mjs) and its workload-pace receipt establish the ordinary queue path. The raw `package-h/before-worker/pixel-eye-probe` archive retains 57 measured samples and the original crops.

**Before evidence.** [Independent overlap sheet and review](../evidence/polish-h/review-office/session-additions/) preserve the exact images and hashes. Worker and Office each directly identified separate luminous contours; root inspected the 29,424 ms crop.

**Technical cause.** Angular Pixel views contain baked raster LEDs. [pixel-head.js](../pixel-head.js) crossfades entire registered head images using [createViewBlend](../awareness.js), so both sets of bright emitters can remain visible while the shell blends.

**Correction.** Pixel now paints one authored visor pair during a mixed head view, inside a narrow feathered mask. The eye center interpolates with the existing view weights; the dominant source view supplies the eye shape. The original shell crossfade, source artwork, gaze policy, crown/mouth and hand attachments remain in place. The extra visor paint is hidden for settled single-view poses. There are no new assets, loops or event owners.

**Verification and author separation.** Worker authored the change. Office independently inspected chronological 16 ms crops and decoded normal-speed recordings in both directions. The revised motion has one coherent eye pair and no distracting jump or detached glow. Thirteen settled render crops match the baseline byte for byte, and all ten mixed view pairs were rendered in both normal and SVG fallback paths. Root inspected the final matched sheet. After freeze, 77 current served files matched `1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9`; the Pixel module exactly matches the independently reviewed native candidate. Entertainment independently tested a live mixed Pixel pose through Studio's public PNG export and inspected the stage/export pair. [Frozen before/after sheet](../evidence/polish-h/worker/pixel-eye/frozen-final/matched-eyes.jpg), [normal-speed clips and exact source receipts](../evidence/polish-h/worker/pixel-eye/README.md), [non-author review](../evidence/polish-h/review-office/session-additions/README.md), and [frozen Studio verification](../evidence/polish-h/studio-final-frozen/README.md).

## H-D05 - Explicit pose commands inherited a frozen head blend

**What looked wrong.** Reset put the work, hands and status at rest, but a previously blended head stayed partially in its working view. On the earlier baseline this could also hold the doubled eye contours. The narrowed/mixed head stayed unchanged for 3,408 ms with idle movement off; this was not a finite recovery interval.

**Reproduce.** In the ordinary viewer, start real authored work, admit another assignment and wait for a mixed front/working intake glance. Press Reset while both weights are nonzero, with idle movement disabled. The captured example retained front .42916 / working .57084 from Reset through +160, +400, +1,600 and +3,408 ms on both c0a8b4c and 1ab0b9c. Also stop at that mixed pose and choose an explicit head view or restart work.

**Before evidence.** [Exact edge-case trace and frames](../evidence/polish-h/performance/final-pixel-reset-edge/receipt.json), [persistent rest-scene head at +3,408 ms](../evidence/polish-h/performance/final-pixel-reset-edge/current-reset-3408.jpg). Office and Worker independently inspected the actual images; within each baseline the sampled head pixels remained identical throughout the supposedly settled interval.

**Technical cause.** In [app.js](../app.js), Stop intentionally copies the composed rendered pose, including viewWeights, to preserve the visible frame. showPose then merged a new explicit named view over that base without releasing the copied weights. movePose also copied them into its destination, making an inherited field look explicitly requested.

**Correction.** An explicit incoming view without its own blend weights now releases the inherited weights in both showPose and movePose. Genuine explicit weights remain authoritative. Stop itself and arm/gaze-only manual changes retain the frozen composite. This repairs the shared handoff for Reset, presets, a new head-view selection, imported/source rest and the start of another work cycle without changing source facts or adding runtime owners. Root authored the two bounded ownership guards. Office and Worker independently inspected the actual before/after head crops for Reset, Stop-to-Left and Stop-to-Replay. Stop keeps identical head pixels, pen ownership and work facts; Reset restores centered front at 0 and 3,408 ms; the explicit left view appears immediately; Replay reaches its intended left view by 400 ms and remains correct at 800/1,600 ms. All 77 served files and all 11 painted PNG hashes of the frozen `4695b2e6895744a0e9a5e158784699aaacc813b8` repeat match that approved candidate. [Before/candidate board](../evidence/polish-h/performance/pose-edge-candidate/head-review.jpg), [frozen public-control receipt](../evidence/polish-h/delivery-checks/pose-handoff-frozen/receipt.json), [independent final source and image readback](../evidence/polish-h/capture-review/final-pose-handoff.md).

## H-R01 - Atlas named expressions needed clearer optic differences

**Classification.** A bounded expressiveness/readability refinement. Atlas's rigid shell is intentional. This was not treated as an anatomical defect or a reason to redraw its established identity.

**Reproduce.** Choose Atlas and compare the ten public expression controls. On the baseline several names used identical optic geometry; sleepy rendered as a fully closed blink. Compare neutral, blink, actual sleep, working and reduced-motion behavior separately.

**Before/after.** [Expression comparisons](../evidence/polish-h/worker/atlas-optic-expressions.jpg), [interaction controls](../evidence/polish-h/worker/atlas-optic-interactions.jpg), [source-pinned receipt](../evidence/polish-h/worker/atlas-optic-receipt.json).

**Correction.** [awareness.js](../awareness.js) and [cast-rig.js](../cast-rig.js) give Atlas bounded lens shifts/scales and a partial sleepy lid, constrained by the fixed aperture. The shell stays planted. Neutral, blink, actual sleeping and the working view match the baseline; all ten expression crops now differ. Worker authored the change and Entertainment independently inspected the actual tight crops and full work scene.

## H-Q01 - Evidence accuracy and reusable-tool corrections

Independent cross-review found several defects in the new H capture layer before delivery. These are QA defects, not production animation regressions:

- An incompatible explicit room could be silently overridden by Studio while the folder/receipt kept the requested name. Authored eligibility now reports a skip; direct captures assert the actual applied room.
- A take-2 request could produce a native first-occurrence video under a take-2 folder. Native films now use an explicit canonical take 0/seed .17, retain requested take/seed and have a take-0 folder. Controlled stills retain real warmup occurrences.
- Windows' default cp1252 reader could reject a UTF-8 caption in a broad receipt. The existing sheet utility now reads/writes explicit UTF-8 and uses an installed Windows Arial font; the original broad-run failure and unmodified captures are preserved, and formatting is separately recovered from those same PNGs.
- A formatter failure could leave the top-level receipt marked complete. Completion now follows successful sheets and motion decoding; an intentional invalid-formatter probe confirms false completion with preserved PNGs.
- Vehicle retirement, keepsake taps and writing pressure were initially mapped too broadly. Dedicated ordinary cases now present the actual vehicle retirement, both interactive props and two queued assignments. Writing intervals were measured at 16 ms to avoid 32 ms sampling aliasing. Exact source/fixture limitations remain in the receipt.
- Combined routes are now valid public CLI selectors. Audio-only bed claims are explicitly scoped to separate sound qualification. Partial final motion sheets no longer allocate empty rows.

Root authored capture-module corrections; Entertainment independently exercised valid and incompatible rooms, take-2/native take-0, actual source-waiting UI, film decoding and the controlled failure. Worker authored additional ordinary companion cases; Office inspected their full rendered contacts/egress/pacing. [QA verification](../evidence/polish-h/studio-full-final/audit-label-verification.json) and [ordinary additions](../evidence/polish-h/review-office/session-additions/receipt.json).

## Preserved limits and owner decisions

The established desk foreground partly masks the cleaner brush/dock and vehicle wheels. Historical Package B evidence already describes this composition; H inspected visible continuous travel and retirement. A wider rear-aisle camera or new detailed brush artwork would be an optional presentation change, not evidence that the hidden mechanism was visually approved.

The all-cast hands, silhouettes and background colleagues retain their established art and character-specific geometry. Broader anatomical redesign or more expressive C-3PO facial swaps are optional owner choices. Idle event frequency and long-term entertainment/fatigue are assessed in bounded sessions; owner extended-use acceptance remains separate.

Physical listening, beat-aligned EQ/echo taste, producer-only waiting glance and AV16 live-source gates remain explicitly open outside this isolated engineering qualification. No fixture or decorative event is promoted into a source-backed work fact.
