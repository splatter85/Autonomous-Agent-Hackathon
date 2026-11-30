# Independent H-D05 paint-to-freeze verification

I inspected the ordinary Pixel screenshots used to qualify the proposed view-handoff fix. The exact capture-time application hash was `86b16109e3be9e900d6e68ae8c16304bd45e9bc2f842bec891232fdc82fb18d8`. I independently compared all 77 served payload SHA-256 values from the candidate capture receipt against the raw Git blobs at the final freeze, `4695b2e6895744a0e9a5e158784699aaacc813b8`. Every payload matched. All 11 original painted PNGs also matched their capture SHA-256. The candidate receipt retains its original execution label. A [new capture on the frozen Git runtime](../delivery-checks/pose-handoff-frozen/receipt.json) also passed. I checked that its entire served-source map, case trace records and driver SHA-256 match the reviewed candidate, and that all 11 newly captured PNGs have identical digests.

- Reset showed the centered Front view on the first sample. The PNG at 3,408 ms has the same digest and the Worker remains at rest with empty hands.
- Stop held the exact pre-Stop rendered head. The active item, queued item, ledger counts and held pen stayed in place.
- Choosing Left after Stop showed the authored view on the first sample and still showed it at 3,408 ms. The held pen and queue stayed in place.
- Restarting work after Stop released the copied base weights by the 160 ms sample. The rendered head reached Left by 400 ms and retained it into the next intake at 800 and 1,600 ms.

[Independent candidate images](../performance/pose-edge-candidate/head-review.jpg) and [candidate receipt](../performance/pose-edge-candidate/receipt.json) retain the painted sequences and source map. The [before board](../performance/pose-edge-before/head-review.jpg) shows the mixed view remaining visually bowed after Reset.
