# AV11 · The Operator’s Workshop sound

## Source and authorship

The AV11 sound-design helper authored the procedural score, Web Audio player, tests and audition recorder for Rick’s Agent Visualizer during this work session. The source is [`sound.js`](../sound.js). Its `synthesizeCue` function generates each 24 kHz mono waveform from seeded noise, resonances and envelopes. The original source code is the input to the WAV exports. There are no recorded voices, library samples, sampled artworks, online services or third-party audio licenses in these recipes. Attribution and redistribution follow the project’s applicable terms. This record establishes the capture and source hashes. It makes no contest-eligibility determination.

| Audible action | Source recipe |
| --- | --- |
| Pneumatic intake and exhaust | Sliding-pitch pipe resonances over shaped, band-limited noise, stereo position follows the route |
| Carrier contact | Short decaying low knock and metallic rim |
| Scanner and printer | Paired optical chirp and a separately timed motor/feed rhythm |
| Paper pickup, placement and rolling | Dry friction transients and a longer textured roll |
| Pen contact and writing | Damped plastic tap and short granular nib strokes |
| Robot movement, thinking and humming | Short servomotor sweeps, a rising/falling two-syllable tone, and a sustained formant-rich tone with four cast tunings |
| Director and Continuity | Distinct ascending and descending two-note intervals with moderate and quiet gain respectively |

## Playback

A direct Sound button gesture unlocks the page’s audio graph. The master starts off. Four category gains feed a shared master, compressor and bounded output. Per-cue gain envelopes avoid hard edges, and moving routes use stereo panning. Variation is deterministic per epoch and event ID. Paired calls carrying the same cue and ID are consumed once. Imported, stale and duplicate facts need no transition sounds. A paused, hidden or muted transition cannot accumulate a replay queue. Cancelling existing voices ramps their gain down in 12 ms. Reduced motion suppresses decorative cues and coalesces role signals. An audio-device or permission failure leaves the visual application available. The player emits no application events and holds no runtime credentials.

## Reproducing evidence

From `visualizer/prototype`, run `node --test sound.test.mjs` and `node qa/sound-evidence.mjs <output-directory> "<Chrome executable>"` using Node 22 or newer. The latter opens an ephemeral loopback fixture in an isolated browser profile and sends a mouse gesture to its enable control. It records the production post-limiter stereo graph using MediaRecorder, then decodes the recording to measure peak, RMS, lateral separation, silent lead-in and the role-level difference. The 65 trials cover four variants of fourteen cues plus movement, hum and thought for each remaining cast member. The fourteen corresponding mono WAV exports use variant zero and Pixel tuning. Recorded Opus and original PCM are identified separately in the manifest.

[65-trial browser audition recording](../evidence/av11-audio/browser-audition.webm) · [Recipes, source hashes, per-file SHA-256, real capture time and cue traces](../evidence/av11-audio/manifest.json)

The audition is an actual browser graph recording. Its timestamps measure JavaScript cue submission and the Web Audio clock. Human headphone/speaker listening, operating-system device latency and Rick’s acceptance remain separate. In-application synchronization and full-cast choreography belong to AV15’s normal/reduced browser matrix.

## Native result

The final Windows Chrome run recorded 55.14 seconds of 48 kHz, two-channel decoded audio. Left/right peaks were 0.3744/0.3838 full scale and RMS levels were 0.05669/0.05330. The centered Continuity cue measured 9.29 dB below Director over the matched first-trial windows. The largest fixture cue-submission delay was 5.8 ms. Each of 65 trial windows contained signal above the test floor, the lead-in was silent, and the sampled intake/outlet energy favored the correct side. All seven sound-specific Node checks passed on the native host. These include recovery from a node-creation failure on a partially initialized graph, which independent code review caught before the final capture.

- Engine SHA-256 `d4dad4ed6aee5d7172d409b9d1483d6391340f5cdde978501906220da2ef95ab`
- Recorder SHA-256 `1e890b0ce2f97d77d67d47b64a4644c7015dd04f5936cd57219ab21e5d9f49b0`
- Recorded WebM SHA-256 `29b0f84e6e0f9ffb0e77dd69bbd23f993347cbb0223f860ade54b7fc42e1e3c4`
