# Ordinary theater clears on the accepted current-work snapshot

Reviewed all **465 consecutive original frames**, 0–464, PTS 0.00–18.56 s at 25 fps, for frozen source `b021dd4961e4768822f4d1619549cc0f617c0629`. I also examined the native-size ceiling fixtures and rear cast in every frame 412–435 and the source work panel in frames 420–423.

| Native frame | Film PTS | Visible result |
| ---: | ---: | --- |
| 421 | 16.84 s | Two overhead fixtures and the rear performers remain visible. The source panel is at position 8 with no reported work. |
| 422 | 16.88 s | The overhead fixtures, light field and rear cast have cleared. Pixel remains at the desk. Source position 9 shows `qa-sheet` working. |
| 423–464 | 16.92–18.56 s | The stage stays clear through the end of the recording. |

The **same captured paint** first shows the new work row and the cleared stage. Adjacent recorded frames bound that change to a 40 ms video interval. The polling witness separately recorded an active ordinary `late-arrival` with `amber-arc` at browser time 16031.0 ms (one stage, two fixtures, twelve owned nodes), a cleared stage at 16225.3 ms (all three counts zero, source working, received one), and the same settled state at 16991.1 ms. The 194.3 ms between the first two observations includes the harness and polling schedule. It does not measure time from publisher action to browser acceptance. The decoded `band` deck remained `deck-1`, playing at 116.999945 BPM with confidence 0.985233. Its position progressed from 15.1394 to 15.3397 to 16.1001 seconds.

The ordinary runtime accepted a current, source-scoped **fixture snapshot** moving from idle to working on this item. This case exercises work-state precedence. The separate [one-event source-priority review](../source-priority-method.md) covers receipt/intake/outbound cue semantics and the unchanged-heartbeat control. Producer acceptance and physical listening remain independently owned.

The original WebM and receipt remain together on Splatter under `%USERPROFILE%\agent-visualizer-visual-audits\package-i-phase2\b021dd4\gates\intake\`. The original video is `page@479d17f5441105fa5996b944d4d1fd30.webm` (6,790,315 bytes, SHA-256 `319784e529cd11740b6ce9895bf5b6868abb62313870ab1a1422f03f72be168e`). The adjacent `receipt.json` SHA-256 is `11ffa0fd777f70e0820f5efdfad2586af8d82da4bf143b83143af977354822b0`.
