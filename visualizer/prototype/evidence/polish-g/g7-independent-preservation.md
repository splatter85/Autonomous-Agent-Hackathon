# G7 independent preservation readback

On Windows Splatter at 23:31 UTC on November 29, the isolated G worktree was at `b12ea00f2a3fdb1818b907c01d720296ae5fb097`. All 331 protected payloads across four physical release directories matched their pinned raw Git bytes, manifest lengths, SHA-256 checksums and allowlists. Each directory contained the expected files, its release manifest and the disabled source template.

| Protected copy | Runtime pin | Payload count | Bytes |
| --- | --- | ---: | ---: |
| Qualified E, Codex adapter handoff | `a85f798ef000934022b64dcfaba782e4e99552e2` | 79 | 13,361,575 |
| Qualified E, Hermes adapter handoff | `a85f798ef000934022b64dcfaba782e4e99552e2` | 79 | 13,361,575 |
| Original F1/F2 preview | `ed7107de5d7f3f5db958f51934bb4f55f0b716b4` | 85 | 13,443,533 |
| Frozen F release | `f388f7965dcf217788f050db7e75ed5bad653961` | 88 | 13,485,726 |

The socket table and native process command lines still showed loopback port 58021 on PID 7316 serving `package-f-ed7107d`, and port 58022 on PID 15964 serving `package-f-f388f79`. The inspection used local process information without sending an HTTP request or changing either listener.

Against the pre-G ledger pin `549cf6dfe5836e69bce1c2f53b00c274fa135f1d`, the established comparator preserved all 37 prior record bodies and their order, 16 prior RAM files, 59 prior art files, eight protected observation/receiving/sandbox paths, the selected task, and the prior work ordering. The only record additions were G and its seven stages. A separate structural check verified the simultaneous AgentWare contest Builder and all six of its stage records. Historical E/F evidence and F work notes were also preserved. The JSON records receipt-time state before G closeout and includes the manifest, inventory, protected-file and selected-task hashes.
