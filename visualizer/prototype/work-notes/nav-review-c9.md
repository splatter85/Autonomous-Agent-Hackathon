# C9 committed navigation review

**Verified revision** `2fec5cbcda69ec8d3e94f0c44910b868cada0e4b`. The committed NAV reader resolved all nine IDs. Its 36 source bindings covered 26 distinct files. Every binding was reported as unchanged from the recorded baseline. The 67-path source inventory has fingerprint `6d461072c49b8d792277a8e39ce1acd3b5a3e72f03a472dc9c32568a66216176`. The committed reader's view fingerprint was `b5e6930229cbc3863e5237fbfe456d61ddc624b648704bd59a024461b248f745`.

| Exact record | First sources verified through the committed reader |
| --- | --- |
| `SRC-visualizer-campaign` | [Campaign stages](../../../docs/campaigns/AGENT-VISUALIZER/README.md) and [checkpoints](../../CHECKPOINTS.md) |
| `SURF-operators-workshop` | [Prototype guide](../README.md), [workstation markup](../index.html) and [Work list](../work-list.js) |
| `JRN-visualizer-observations` | [Saved-export contract](../RUNTIME_INTERFACE.md), [observation reducer](../observations.js) and [Work list](../work-list.js) |
| `SRC-visualizer-rig` | [Scene](../scene.js), [motion](../motion.js) and [calibration](../scene-calibration.json) |
| `SRC-prompt-sequence`, `SRC-ethos-rule-books`, `SRC-shared-inbox`, `SRC-bench-evidence`, `GAP-bootstrap` | The receiving-desk routes retained their original IDs and source owners, including [build order v14](../../../setup/BUILD_ORDER_MINIMAL_V14.md) and [architecture](../../../docs/ARCHITECTURE.md). |

I opened the campaign, observation contract and v14 build order with `nav read` at this commit. The SHA-256 returned for each matched a separate hash of its Git blob bytes. The native `setup verify` also verified nine committed NAV records, NAV freshness and RAM configuration. The [candidate provenance tables](provenance-review-c9.md) still apply to all 105 code, configuration and media paths. Their path sets, Git blob IDs and SHA-256 values match the audited implementation at `899342662a3bf7c378f38d55b2c4449bd7b0c2d7`.

## Native maintenance receipt

The managed setup profile applied exactly two changes, `eutonos.nav.json` and `eutonos.adoption.json`. Its host effect was `visualizer-nav-profile-c9-20261127`. Native `setup verify-profile` verified the managed bytes, owners and selected modules. The profile can be verified again from the repository root using the installed wrapper. The following PowerShell creates the request from the committed adoption profile.

```powershell
$requestPath = Join-Path $env:TEMP "agent-visualizer-adoption-profile.json"
$profile = (Get-Content -Raw eutonos.adoption.json | ConvertFrom-Json).adoption_profile
[System.IO.File]::WriteAllText($requestPath, ($profile | ConvertTo-Json -Depth 20), [System.Text.UTF8Encoding]::new($false))
python -B tools/eutonos_project.py setup verify-profile --request $requestPath
```

The native archive retains eight receipts from the first run, which stopped when the implementation plan changed. The corrected run completed 16 sweeps and 20 receipts. Changing the root README checkout to canonical LF then required one maintenance sweep and two receipts. The final run `hackathon-nav-visualizer-c9-canonical-readme-20261127` reported current source and maps, nine routes and zero unresolved paths or records. A subsequent `nav maintenance` reported no changes. Host attempt `nav-visualizer-c9` closed at generation 2 and released all 14 reservations, with no unfinished effects. The receipts establish source routing and freshness. AV11 awaits the actual ETHOS producer, and AV12 retains owner acceptance.
