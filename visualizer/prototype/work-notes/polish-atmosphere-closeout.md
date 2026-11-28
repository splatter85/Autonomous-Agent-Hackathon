# Atmospheric polish: P17, P18, P19

Owner-approved continuation of the polish branch at 156279b. The additional owner request explicitly prioritizes sunset through the window and illuminated dust. Existing room artwork and calibrated robot, desk, tube and prop geometry are unchanged.

## P17 — Daylight, sunset and dust

- The default decorative day lasts 18 minutes and begins at 14:15. Optional Local clock reads the browser device's civil time; it does not look up geographic sunrise/sunset.
- Light interpolates continuously between dawn, daylight, golden hour and night. A moving sun, warm window glow, oblique soft shafts, drifting dust contained within those shafts and matching desk reflections share the same projected direction. Night uses cooler ambient light, a dim window with stars/moon where appropriate and restrained sconce glows.
- Each window has registered masks for its aperture and mullions. Window artwork stays behind the cast; desk light is constrained to the worktop. The observatory retains its painted twilight landscape rather than fabricating full 3D exterior scenery.

## P18 — Simulated weather

- Local weather episodes gradually change through clear, clouds, rain, snow, distant storm and clearing rainbow where appropriate. Rain/snow have original looping synthesized beds, clouds have a quiet wind bed, and isolated thunder cues use the existing sound engine and quiet budget. One gentle storm illumination pulse at a time, no rapid flashes.
- The observatory uses clear/high-cloud conditions only; the wooded study excludes rainbows. Actual weather is not claimed. Window effects are masked behind frames; strong weather obscures direct sun and reduces room illumination.
- Mute, pause, hidden tab, reduced motion, reset and teardown clear inappropriate effects/sound. The existing Office life control governs atmosphere and there is a separate checkbox. No new network connections or audio context are introduced.

## P19 — Room surprises

- Bright studio: hot-air balloon, flock of birds.
- Teal study: drifting leaves, fireflies.
- Orbit observatory: satellite, shooting star.
- Glasshouse atelier: butterfly, dragonfly.
- Local randomized cooldowns, time eligibility and a quiet background admission guard constrain these events. They never claim work activity or change the state reducer. A new work cycle cancels a current surprise; passive weather can continue while work runs. Saved imports remain settled and silent; a maintained source must be current before background presentation is enabled.
- Animation Lab → Window, time & weather provides time/weather previews and an event preview button. No changes to ETHOS or sandbox submission.

## Qualification

- Final package suite: 148/148 passing.
- Installed headed Chrome with controlled 32 ms presentation clock: 50 recorded passing checks, 31 rendered captures, all four rooms at four time presets and all eight room-specific events. Checked moving dust in every room, window masks, desk reflections, weather sound beds, thunder occurrence, mute, interruption by a new real demonstration, complete dispatch and exact facts, reduced motion, toggles and saved-import behavior. Zero page errors and failed resources.
- Source and capture SHA-256 verified; see [receipt](../evidence/polish-atmosphere/receipt.json) and [summary](../evidence/polish-atmosphere/summary.json).
- First qualification exposed an event admission issue in an untouched authored demo (no idle history event); fixed by permitting independent background events in the explicitly labeled ready/idle authored demonstration without relaxing real-source idle checks. Inspected actual sunset/night renders and adjusted shaft direction, dust visibility, moon fade, worktop clipping and overcast precipitation visibility. Earlier attempts retained locally.
- The effects use layered 2D projection and synthetic audio. No physical listening, full native-performance soak, real geographic solar model, complete C20 requalification or C21 integration is claimed.
