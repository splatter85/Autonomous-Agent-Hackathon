# Combined animation rehearsal

The ordinary viewer on Windows Splatter completed a local work cycle in each of four cast and room pairings. Each then ran for 1,201,200 simulated ms using forward Chromium animation ticks and a reproducible random sequence. The room-specific sheets include natural idle holds, foreground and background events, and the atmosphere-off endpoint. The completed local result and all five work counts stayed stable during every quiet passage.

- [Pixel in Bright Studio](quiet-pixel.jpg)
- [Sonny in Teal Study](quiet-nexus.jpg)
- [Atlas in Orbit Observatory](quiet-atlas.jpg)
- [C-3PO in Glasshouse Atelier](quiet-aureus.jpg)

| Cast and room | Random seed | Idle phase labels sampled | Director selections |
| --- | ---: | ---: | ---: |
| Pixel · Bright Studio | .17 | 8 | 6 |
| Sonny · Teal Study | .39 | 8 | 8 |
| Atlas · Orbit Observatory | .61 | 8 | 7 |
| C-3PO · Glasshouse Atelier | .83 | 7 | 8 |

The 29 selections included office visits, keepsakes and desk play, and room-specific scenes. Examples include the Bright birthday gathering, the Study passers, the Observatory satellite and meteor, and the Glasshouse dragonflies. These counts describe four bounded seeded rehearsals. Owner fatigue and listening require their separate review.

The [work and props sequence](work-and-props.jpg) shows the spinning top before and after a viewer tap, work admission, the held receiving closeup, pause returning the camera to wide on the same animation tick, writing after resume, and a cast rotation after release. The local task stays in the work list and sends no capsule.

The [fixture sequence](source-waiting-and-recovery.jpg) starts from a complete idle snapshot, accepts a single incremental mail receipt, interrupts the delivery on transport loss, then accepts a complete reconnect snapshot in waiting-for-input. Subsequent accepted activity moves the same item to working and returns the Worker to explicit idle. The receipt stays single, the work desk stays quiet while waiting, and labels move from Current to Last known and back to Current. The producer-only waiting glance remains an AV16-dependent case.

The [measured case receipt](receipt.json) records the cast, room, animation clock, actual selected frames, source attribution and served source hashes. The [constant-RNG stress receipt](constant-rng-stress.json) retains an earlier run with the same `.69` random value on every call. In that artificial case Pixel and Atlas had no discretionary director selections during the quiet passage. Sonny and C-3PO had eight each. This check was preserved alongside the representative sequence for visibility into recurrence.

From the prototype directory run `node qa/polish-h-session-review.mjs EMPTY_OUTPUT --quick` with the installed Windows Playwright driver selected in `PLAYWRIGHT_MODULE`. The [real-time video review](../session-native/README.md) records a separate native session.
