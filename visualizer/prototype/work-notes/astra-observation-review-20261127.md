# Independent review of the saved-observation importer

The cast/rooms worker reviewed the runtime worker's implementation and ran the eight original source tests independently. Initial SHA-256 values were `d752edd96caa639e8a26eb0127c9869b44ab250e10a1678dab221f353aa9fc34` for observations.js, `03e00fea2751afc2db8277d3bd0505655079e53e68cc404a167a7fb0c8e72e8d` for its tests and `5a98a2715ab17e2631b0918561e6e3708bf0179bd959849c9b5e3e83893d1492` for RUNTIME_INTERFACE.md.

## Findings on the initial version

| Independent probe | Observed behavior | Requested disposition |
| --- | --- | --- |
| Snapshot at 0, then two gapped events at 3 setting Director to opposite values, followed by a covering snapshot | The contradictory event pair was accepted because only applied contiguous sequences retained fingerprints. | Check a repeated occurrence's identity even when either copy could not advance the cursor. |
| Dispatch transfer X for item A, then delivery X for item B | Both events were accepted with the same transfer identity and incompatible item binding. | Preserve the observed item binding whenever a transfer-bearing event supplies it. |
| Known unresolved note, then a partial snapshot makes membership stale, then review closure at 3 and a complete snapshot at that same position listing the closed note | The queue was reported current with the expressly closed note. | Compare a same-position complete fact against the explicit observation even when the previous collection was incomplete. |

## Confirmed behavior and source claims

Independent synthetic imports retained the old count and unresolved membership across disconnection, distinguished unknown from known empty, deduplicated repeated item IDs, and returned settled views with no animation cue. The importer has no network, clock, file-system, execution or service activation path. The outer scope requires source, worker, run and queue. Source consistency outside that envelope remains a producer responsibility. The browser labels the supplied file, distinguishes stale values and keeps imported idle status out of the demonstration's idle timer.

All eight relative APL source links in RUNTIME_INTERFACE.md resolved in the repository at `ff7db7d67c25ff83ce9d997a640260e4e1bf2ea9`. The Run3 inventory contains versions and member digests. The intake contract's completion marker applies to a work order. The continuity monitor implements thread-scoped paginated turns and host control reads native Goal status. The historical Hermes audit reports replay capabilities and turn/session outcomes. These sources do not establish a transport for this visualizer, source-specific joined watermarks, or verified counts from a running entry. The explicit qualification limits in the interface document match the inspected artifacts.

## Recheck

The repaired reducer rejected all three initial contradictory documents in an independent Node process. I also checked that a later gapped observation B, a late historical observation A and a covering snapshot containing both are accepted when the initial cut contains only A. That sequence correctly ends at 2 with both an identity-list and a total-only initial baseline. Ten adapter tests passed after the repair. The reviewed reducer SHA-256 is `2ba7946e750711009f7b2cdcdd6cdc7eb33df1cadce01048d808006ab1a6d6b2`. The reviewed tests are `ec114c87f18d44470f4192c094f985b7e39aabfa05c9c33a5fcb5d30b1d98127`. The scope is a settled sanitized file. No live-source behavior or owner acceptance was exercised.
