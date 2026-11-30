# Independent playback clock review

The choreography implementer tested the audio owner and beat detector independently on Splatter on 2026-11-30. All 30 generated waveforms produced the expected pulse speed. The largest measured origin error was 3 ms. These measurements cover digital PCM and the application clock. Speaker output and commercial recordings were outside this sample.

## Generated waveform matrix

Each 45-second, 6 kHz mono fixture starts on a 0.173 s offset and combines a decaying 70 Hz kick, a seeded noise hat half a beat later and a quiet 220 Hz bed. The kick amplitude is 0.5 and the five hat amplitudes, in column order below, are 0.00, 0.09, 0.22, 0.44 and 0.65. The noise generator begins at 83 and advances by `Math.imul(1664525,state)+1013904223` modulo 2³² per sample. Exponential decay constants are 38/s for the kick and 52/s for the hat. BPM and origin shown for each row were identical across its five hat levels.

| Input BPM | Measured BPM | Measured origin (s) | Local confidences at the five hat levels |
| ---: | ---: | ---: | --- |
| 72 | 72.000 | 0.173 | 0.987, 0.987, 0.987, 0.961, 0.984 |
| 82 | 81.999 | 0.172 | 0.986, 0.986, 0.986, 0.961, 0.985 |
| 88 | 88.000 | 0.172 | 0.986, 0.986, 0.986, 0.958, 0.985 |
| 100 | 100.000 | 0.170 | 1.000, 1.000, 1.000, 0.965, 0.944 |
| 117 | 116.999 | 0.172 | 0.985, 0.985, 0.985, 0.956, 0.930 |
| 149 | 149.000 | 0.172 | 0.985, 0.985, 0.985, 0.957, 0.929 |

The first probe found high-confidence double tempo on the strongest hat at 72, 82 and 88 BPM. The detector now checks repeating low-frequency accent alternation before accepting a subdivision. The independent repeat produced the figures above. Additional 60-second fixtures exercised a 0.19 s phase displacement, a 117-to-103 BPM change and silence at 22–33 s. Where a passage disagreed with the chosen grid, the detector withheld local qualification. The silence fixture yielded qualified ranges of approximately 0.17–22.10 s and 36.07–60.00 s.

## Application behavior

The clock binds to the dominant audible deck and its occurrence ID. Its unwrapped beat uses the actual source position with integrated playback-rate changes. Local evidence, an eligible genre and active playback gate it. Suspended, muted and hidden scenarios return an empty clock. The legacy generic beat-phase fallback does not feed performance playback.

Content tags preserve explicit workload membership and reuse the same audio blob across folders. Boy Band wins a deterministic tie when both performance genres are eligible. Country membership and allowed workloads retain separate eligibility.

The independent command `node --test performance-beat-grid.test.mjs automatic-dj.test.mjs` passed all 20 audio tests. A combined repeat with `background-colleagues.test.mjs` and `music-performance.test.mjs` passed all 32 tests.

## Reviewed source SHA-256

Paths are relative to `visualizer/prototype`.

| File | SHA-256 |
| --- | --- |
| `music-tags.mjs` | `be444871036843b9f39807275192790c394ae0572d20d2f486b248a2302c37fd` |
| `c18-dj-library.mjs` | `f3a04339e98298111fad25503f02e3a8a361777e13ea02add66355c2251aec78` |
| `music-setup.html` | `25822057d857553bf5dd3fc1dab96d63729d99c28d83ecfe838d4843bf843f01` |
| `automatic-dj-core.mjs` | `5d0e325c0d748008b9d8959e66036e4dc4517d384b7ec8803202a50997a3e48c` |
| `automatic-dj.mjs` | `22716a58d395f9003d30558ea4f7ef6c21b502ab1c6b77bb3879a46f673ff235` |
| `performance-beat-grid.mjs` | `547366d5af5654521018d87420bfac0c55e2fc3b902929ee667a0346663314e1` |
| `performance-beat-grid.test.mjs` | `e6bdc66dacea5248ad6b5d4e2e9ca469cbfb8d0825b87ce9e006359ae379c939` |
| `automatic-dj.test.mjs` | `14feb1793f4797b164761157f0dce6a11fa7ea41cfbfbb466bf358e3f908f762` |
