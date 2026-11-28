# AV19 automatic workshop soundtrack

The Workshop owns one automatic music program. Select tracks at setup, then use the accessible **Music volume** slider during normal operation. The checked-in configuration has three empty groups. The program stays silent and the Workshop remains usable until an owner configures suitable local audio. This slice has no owner music assets. The audio used by the tests is original synthetic signal generated in memory.

## Local owner setup

Serve the existing prototype from its documented HTTPS or trusted loopback URL. Copy audio you are allowed to use into a local `visualizer/prototype/music/` directory served by the same origin. Keep a private configuration and private media out of source control. Open `visualizer/prototype/automatic-dj.config.json` locally, set the version to `1`, and list opaque track IDs in exactly the `calm`, `ramp` and `high` groups. Assigning one track to multiple groups is allowed. A group can be empty. An optional `fallback` object lists allowed alternate groups per requested group, in preference order.

```json
{
  "version": 1,
  "groups": {
    "calm": ["track-a"],
    "ramp": [],
    "high": []
  },
  "fallback": {
    "ramp": ["calm"],
    "high": ["calm"]
  },
  "tracks": [
    {
      "id": "track-a",
      "src": "music/owner-approved-a.wav",
      "label": "Local selection A"
    }
  ]
}
```

The example filename requires a corresponding file. The supported container extensions are WAV, MP3, M4A, AAC, Ogg/Opus, and FLAC, subject to browser codec support and media validation. Use ASCII file names with letters, digits, hyphens, underscores, and internal periods. Source URLs are relative to the prototype and may have at most three further directory levels under `music/`. The player rejects URL redirects, traversal, absolute URLs, unsupported extensions, repeated IDs or filenames, invalid group links, and nontext labels. A manifest is limited to 48 KiB and 30 track entries, with at most 20 entries per group. Each file is limited to 20 MiB and 4–240 seconds of source audio. The player probes duration before decoding and accepts mono or stereo. Oversized, unavailable and unsupported files remain silent. A decoder may still decline a format even if the filename has a supported extension.

The owner may add `trim: { "in": 1, "out": 150 }` in media seconds. To enable a qualified transition candidate, supply `timing: { "analysis": "measured-constant-grid-v1", "confidence": 0.98, "bpm": 120, "downbeat": 0, "phraseBeats": 8 }` only for a grid measured against that exact recording. Confidence is a supplied score. The player independently checks PCM transients on the planned outgoing and incoming grid across the proposed overlap. It cannot infer phrase structure, key, vocal separation, or tempo variations from an arbitrary file. Cue markers and an optional `echoExit: true` in `timing` belong to setup. A file with no usable timing can still play with a plain fade. Reload after adjusting the local manifest or relocating files. No external service or filesystem permission is needed by the player because the selected files are served by the existing same-origin static host.

A configured page tries once on startup if it has a remembered nonzero owner value. With autoplay blocked, use the volume slider once to request playback. Value zero reaches the final music gain after a 35 ms ramp and the DJ releases its music decks and ownership. Volume is stored per origin where storage permits. Another tab can store its own deliberate preference, and the sounding tab keeps its chosen volume. The next tab may start when it has browser permission and the current owner releases the Web Lock. Same-origin tabs in the same browser storage partition are the ownership scope. Other origins, profiles, devices, and unrelated players are outside that scope. A host without Web Locks remains silent. Ordinary tab visibility changes do not create a second music owner. A persisted history entry releases ownership. A still-running interrupted tab has a 12-second grace period before dropping its decks and lock. A browser-frozen tab reconciles when its code can run again, and a closed browsing context releases its lock through the browser.

## Workload and transitions

The DJ consumes an accepted, read-only projection from the visualizer. It requires a scope, sequence, source mode, worker state, pending count, and remaining freshness. Current demonstration cuts are labeled as demonstration. Imported historical cuts do not establish live workload or producer freshness. Paused, stopped, disconnected, unavailable and unknown stay distinct from verified idle. A scope change rebaselines pressure and the last 32 active scope watermarks reject reordered or duplicate packets. An explicitly reselected prior scope can resume at a newer sequence. A current source must provide newly accepted cuts within its freshness window. Repeated copies of an unchanged packet do not renew it.

The controller starts at calm, waits 8 seconds to enter ramp from verified active or pending work, and requires at least four pending entries for 15 seconds before requesting high. High can fall after pending stays at two or below for 20 seconds. Ramp returns to calm after 20 seconds of verified idle. Qualified target changes respect a 30-second minimum dwell. An expired cut cannot escalate. An 8-second stale grace retains the last target before neutral music is requested. Pending and active fields are independent. Workload never changes the volume.

| Capability | Conditions and behavior |
| --- | --- |
| Automatic continuation | Selects only owner groups, maintains one current track plus one successor, and avoids an immediate repeat if another candidate exists. A single eligible track can repeat at its scheduled end with nonoverlapping envelopes. A previously playing available group can continue with a degraded status when the requested group is missing. |
| Easy fallback | Uses complementary gain crossfade of up to four seconds where two decks are ready. A track with no ready successor gets a short fade to silence. Unavailable files are retried no more often than every 45 seconds. |
| Qualified beat and phrase handoff | Uses supplied high-confidence constant-tempo phrase metadata plus actual PCM onset verification in both excerpts, with enough clip left for the full return to native tempo. Tempo difference is capped at 4%. The audio-clock planner searches up to nine seconds for compatible future scheduling and uses a plain fade if the grid, cue bounds, or timing cannot be supported. |
| Bass, filter and tempo | Valid beat transitions exchange low shelf gain and sweep the outgoing low-pass filter. The incoming deck returns to its native rate over four beats after the overlap. The Web Audio rate adjustment changes pitch proportionally. |
| Echo exit | Eligible only on a descending group change when the source setup opts in and both grids qualify. A short controlled feedback tail ends within two beat intervals. |
| Output and lifecycle | Two bounded decks use one music AudioContext with a fixed headroom gain, a compressor guard, then the owner volume. The separate Workshop effects graph is independent. No music timing depends on animation frames, character appearance, or reduced motion. No work events are created by music. |

## Verification and open gates

Run the focused Node tests from `visualizer/prototype`:

```powershell
node --test automatic-dj.test.mjs
```

Run the genuine browser regression with Python Playwright and Chromium installed:

```powershell
$env:DJ_PROOF_CHROME = "$env:LOCALAPPDATA\ms-playwright\chromium-1248\chrome-win64\chrome.exe"
python -X utf8 qa/automatic-dj-browser.py
```

The browser script serves a disposable loopback fixture and generated WAV data in memory. It leaves the tracked empty manifest and artwork untouched. It verifies default autoplay denial on a fresh page, a real keyboard slider interaction, measured analyser output, same-origin two-tab contention and takeover, the scheduled beat handoff, zero during the handoff, and OfflineAudioContext output for the echo path with a no-echo control. The test has no autoplay-policy override. The offline signal and analyser measure digital output. Human listening, preferred music, long-session fatigue, actual browser audio-device output, other browser families, the live producer, and AV17 judge acceptance remain separate checks.

### C16 Windows verification

On Splatter, Node v26.13.0 passed nine focused tests. Chromium 156.0.8078.4 completed the real browser probe in 15.52 seconds with zero page errors. The fresh configured page first reported browser permission blocked. A browser-dispatched keyboard interaction with the volume slider advanced it from 45% to 46% and started the analyser-observed output. The second tab started at exact zero RMS while excluded, then measured 0.020358 RMS after takeover. The first tab reached zero RMS 60.95 ms after the test began the slider-to-zero interaction during the ongoing mix, including input and analyser delay.

The live audio-clock handoff used a four-second qualified overlap at rate 0.97561. Independent isolated deck measurements of four rendered beat onsets returned residuals of +2.041, 0, +1.361, and −0.680 ms. The descending echo mix had peak magnitude 0.308132, maximum adjacent sample change 0.004799, and overlap RMS 0.032291. The fade with echo differed from the control inside the tail, then matched it within the test tolerance after the two-beat tail. A first disposable signal fixture had a discontinuous generated pulse and failed the transient test. Its corrected smooth attack, the reporting key correction, and an onset detector relative to each deck's local signal baseline were verified in the passing rerun.

| Candidate input | SHA-256 |
| --- | --- |
| `automatic-dj.mjs` | `98246404e5800bacb8a69cecb4829eac65f7a2db8b02f77ebf8c643c217a45b0` |
| `automatic-dj-core.mjs` | `6d222b7bb8cd2ae1363fac25376886807100b2945feda2219fe79f6952c96179` |
| `automatic-dj.config.json` | `ded9d360cb1dae86a1c381fe69cd2afbd19cbdd47153bb5cf9347c7d2f36ba2f` |
| `automatic-dj.test.mjs` | `dd2e2274269717882564eb4efe96ad1bda374897ee58c8c43d7949bcffc2c94d` |
