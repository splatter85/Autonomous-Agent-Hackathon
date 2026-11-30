# Package F music-driven worker motion

The ordinary workshop listens to the playing DJ mix for repeated low-frequency attacks. Pixel, Sonny and C-3PO dip their heads at the neck. Atlas dips its lens inside the fixed shell aperture. The working pose uses 65% of the idle movement. Source facts, pose selection, arms, grip ownership and paper remain with their existing owners.

**Signal.** An eligible worker samples a music-only Web Audio analyser from the existing display loop. It taps the mix after the compressor and before the music-volume fader. It reads the frequency bins within 36–155 Hz. A rise above the decaying reference and a second attack within 1.3 seconds admit a short downstroke and return. A sustained note cannot retrigger that envelope on elapsed time alone. Tracks need no timing metadata. The analyser is created on the first eligible frame during actual playback. The DJ's running context, ownership, volume and scheduled deck bounds gate all reads. The independent workshop-effects volume does not control the soundtrack.

**Eligibility.** The viewer admits a fresh quiet idle pose or a head-down working pose. For an authored writing cycle the pen must be held over the paper in the writing phase. An attached source must actually report current working activity and an active item to admit its settled working pose. The studio, imported cuts, unknown activity, motion suppression, stopping, hiding, manual posing and higher-priority interactions retain their existing behavior.

## Native graph and rendered motion

Windows Splatter, Chromium 147.0.7727.15. The [driver](../qa/polish-f-music-check.mjs) served original in-memory PCM from a loopback fixture. It compared the audio context's actual scheduled source start with each head or lens transform sampled on native animation frames. The 76 Hz bass attacks varied between 420 and 680 ms. No track supplied a beat grid.

| State | Observation |
| --- | --- |
| Four seated working cast members | Five observed transform peaks per character. Peaks fell 70–90 ms after the authored attack, including FFT, neck attack and video frame sampling. |
| Pixel, fresh idle | Five peaks over 187 frames. |
| Head-down writing demonstration | 151 sampled frames. On bobbing frames the transformed pen pinch coincided with the registered grip to a measured 0 scene units. Stop cleared the dip on 49 subsequent frames and Reset returned zero. |
| Treble-only attacks and sustained bass | Each produced one stationary Pixel head transform across 199 frames. |
| Reduced motion, hidden notification, music volume zero | Zero dips on 55, 40 and 43 frames respectively. Motion resumed on fresh music after reduced motion was disabled. |
| Unknown source activity | Zero dips across 103 frames despite the active bass track. |
| Isolated studio | Zero music configuration or observation-source requests. |

[Raw graph/pose receipt](../evidence/polish-f/music/receipt.json) · [Working frame](../evidence/polish-f/music/pixel-working-down.jpg) · [Settled frame](../evidence/polish-f/music/pixel-working-rest.jpg)

The receipt SHA-256 is `459364b7f12110a26d637c194f42280f58a7d60324604eb878b62a8bae1d1760`. It records served source hashes, fixture hashes, browser version, per-peak lag, registered SVG transforms and screenshot hashes. The matrix sampled app.js at SHA-256 `d203f821eab807b42d1ae205ab26eedd076e200e7021d76a9a9a4d0a6058f48c`. A subsequent independent longer work run exposed one frame of residual head motion as work switched from writing to considering. The integration owner moved the clear to the phase change and eliminated a redundant full-rig render. The independent F6 check covers that boundary on the final integration. The physical browser output was muted. Owner listening, visual preference and fatigue acceptance remain separate.

The focused Node suite passed 19 tests across the detector, DJ and existing micro-acting. It covers quiet/isolated attacks, time discontinuity, late scheduled decks, suspension, ownership, mute, meter creation and disposal. The [independent F3 native-clock checks](../evidence/polish-f/music/f3-independent/README.md) cover the separate studio capture and playback controls.
