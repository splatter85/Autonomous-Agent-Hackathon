# Independent review of ordinary scheduling and work priority

The effects author reviewed the choreography policy, the app’s admission and cancellation paths, and the seated Worker integration. Root authored the app repair and captured the source-interruption evidence. The qualification helper operates the serialized browser suite.

## Scheduling

The independent check drove the public production engine with simulated dominant-deck samples at eight tempos from 58 to 180 BPM. It exercised 3,600 deck occurrences, alternated genre and source scope, injected low-confidence intervals and sought backwards on selected decks. Fifteen-occurrence intervals included a simulated visibility gap during which elapsed time advanced independently of presentation time. This establishes deterministic policy behavior. The native soak supplies the separate wall-clock result. [Reproducible check](independent-policy.mjs) · [Counts and source hashes](independent-policy.json)

| Outcome | Observed |
| --- | ---: |
| Admitted performances | 2,584 |
| Plain story | 2,226 |
| No effects | 2,041 |
| Late arrival / wrong count / solo | 96 / 70 / 65 |
| Bell investigates / interrupts / joins | 27 / 14 / 11 |
| Worker answers | 75 |

I checked elapsed and occurrence gaps independently for each selected feature, the Bell family, each repeated look, the eight-performance story budget and dense-fog spacing. Every admitted selection satisfied the checks. At music-performance SHA-256 `bb969cbfb4a574c0c2245429713c6e3ecd95f0c8d791643259ec7432b4a947b1` and variations `2f285e149b6512996d26860429789809066bc734dea9031daf4fd2a7cc71fb00`, the 23 combined engine, policy and Worker checks passed. Code inspection found eight retained recent selections, one last-use entry per finite story/look ID, and at most 96 recent playback occurrence IDs. The original admission dwell measures eligible presentation time. Feature and look fatigue rules use elapsed time from the ordinary frame callback.

## Active work interruption

I identified a continuation path in which the current source remained in the working phase while its active item changed. The feed replaced the observation, but the previous comparison only tracked whether work was active. Role flags remained quiet, the deck and source scope stayed the same, and the next frame continued the old performance. A new queue or outbound occurrence also carried a different cue type from a receipt.

The original headed ordinary reproduction showed a Bell investigation, two warm ceiling spots and eight owned stage/cast/effect nodes still present after the source moved from A to B. Root changed the callback to inspect the previous fresh activity and to stop on accepted receipt, intake or outbound cues. I inspected the before/after painted active-item capture. The shafts, ceiling heads and cast clear on replacement while Pixel, the copier, desk and Received 2 readout remain in position. [Original reproduction](../source-priority-before/receipt.json) · [Painted before](../source-priority-after/active-item/before.png) · [Painted after](../source-priority-after/active-item/after.png)

The corrected headed run used Chromium 156.0.8078.4, the same decoded 117 BPM fixture and app SHA-256 `d0990887ed8c115a49bd207f41dd47ae9da5aa9ec7f9507af96a05e0ade35689`. The same-item heartbeat retained all eight nodes in each case. At the accepted change, each group dropped to zero, the Worker answer cleared, and the audible occurrence remained `deck-1`. Source facts updated independently. [Corrected receipt](../source-priority-after-corrected-fixture/receipt.json)

| Accepted source change | Item after | Pending after | Dispatched after | Owned nodes after |
| --- | --- | ---: | --- | ---: |
| Working item A replaced by B | B | 0 | Empty | 0 |
| One contiguous queue entry | A | 1 | Empty | 0 |
| One contiguous outbound occurrence | A | 0 | transfer-A | 0 |

Received stayed at 2 and Completed at 0 throughout. The separately eligible background music groove may return during stable working activity. The reported zero applies to the canceled theatrical owners.

The first queue/outbound fixture sent a snapshot and event in one catch-up batch. Its retained receipts describe settled facts. The observation reducer deliberately suppresses transient occurrence cues for that input. The intervening failed run preserved this distinction and its native files. The corrected single-event run establishes the two event cases. [Intermediate diagnostic](../source-priority-after/receipt.json)
