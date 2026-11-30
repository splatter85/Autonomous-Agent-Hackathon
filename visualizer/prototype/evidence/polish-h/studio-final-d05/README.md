# Studio regression on the final Package H runtime

Splatter Chromium 156.0.8078.4 tested runtime `4695b2e6895744a0e9a5e158784699aaacc813b8`.

| Check | Result | Evidence |
| --- | --- | --- |
| Full Studio | 207 direct actions, 27 reference rows, 12 Delayed outcomes and four rendered screenshots | [Full receipt](full-receipt.json) |
| Reset | A stopped Pixel front/thinking blend yielded to the explicit default front view | [Handoff receipt](head-handoff-receipt.json) |
| Explicit Right | A stopped mixed pose yielded to a pure Right view. Two real public Capture PNGs decode at 1536 by 865. | [Rendered comparison](pixel-handoff.jpg) |
| Restart | The restarted cycle took ownership of its explicit Left base pose during the first tween. The authored pose cleared the held weights. The live rendered pose used a fresh one-hot thinking overlay at the sampled mark. | [Handoff receipt](head-handoff-receipt.json) |

The controlled Pixel probe used the public Studio `work.overlap` case in Bright. It paused a visible mixed front/thinking head and used the viewer's Stop control to hold it before applying each new action on a separate run. The four-panel comparison includes the public mixed PNG, the public explicit Right PNG and its matching stage, and the reset stage. This is a targeted mixed pose and capture test.

The [archive index](archive-index.json) records served hashes verified against frozen Git blobs and locates the source screenshots, exports and receipts on Splatter.

[Historical Pixel PNG checkpoint at `1ab0b9c`](../studio-final-frozen/README.md)
