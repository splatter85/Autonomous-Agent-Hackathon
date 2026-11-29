# Independent native-clock review of F3

On November 29 on Windows Splatter, a non-author used Chromium's native animation and Web Audio clocks with the synthetic test studio and output muted. The receipts list the hashes of all served resources and their test drivers.

- Pixel's 3,200 ms idle-pen bookmark produced a 2,441,065-byte PNG. The canonical pose, held props and animation clock stayed identical across 380 ms of real time. A forward capture reached 6,100 ms in the same run.
- The rolling passer repeated into iteration 2. Stop retained its selection for Replay and rejected frame export. A second run verified the same rejection while a new character's artwork loaded, followed by a capturable settled manual pose.
- A manual pause after writing began held the actual pen, pose, prop geometry and clock across 450 ms of native animation. Resume advanced the pen. At this phase boundary the original studio label lagged the underlying work phase by one frame; the follow-up at the first writing frame verified the canonical owner, studio status and captured PNG metadata all reported “Writing with the nib on the paper.” The actual grasp and pen position remained unchanged across 420 ms. The final PNG was 2,447,692 bytes. See [the independent readback](native-work-phase.json).
- Public batch cancellation and page-cache hide during an outstanding batch each left an empty tray and stopped the child. Replacing a birthday capture with a 1,400 ms idle-pen capture removed the birthday banner and preserved the replacement. The studio made zero observation-source or automatic-DJ configuration requests.

The first run completed the four clock/ownership assertions, then its driver tried to select a batch option while the inspection panel was collapsed. Its original partial receipt and driver are retained. The second driver opened the panel, used normal floating-point tolerance for a timestamp subtraction and completed the remaining public-control checks. The first driver's stopped selection is recorded under `office.passer-rolling` in the raw receipt.

The drivers run from the repository root with the established `PLAYWRIGHT_MODULE` and a temporary output JSON path as the sole argument. No operator music, real work feed, live desk, existing release or playback preference was touched.
