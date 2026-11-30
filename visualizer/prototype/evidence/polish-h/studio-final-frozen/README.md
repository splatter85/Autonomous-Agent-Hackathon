# Historical Studio regression at the Package H Pixel checkpoint

[Latest qualified Studio regression on `4695b2e`](../studio-final-d05/README.md)

Splatter Chromium 156.0.8078.4 served runtime `1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9`.

| Check | Result | Receipt |
| --- | --- | --- |
| Full Studio | 207 direct actions, 27 catalog reference rows, 12 Delayed outcomes and four rendered screenshots | [Full receipt](full-receipt.json) |
| Foreground recipes | Five public recipes, 24 exact forward marks, gallery and PNG checks | [Foreground receipt](foreground-receipt.json) |
| Pixel mixed head | Same paused face view in the Studio stage and a decoded 1536 by 865 public Capture PNG | [Pixel receipt](pixel-mixed-png-receipt.json) |

The Pixel check ran `work.overlap` in Bright. The sampled pose blended 79.1% front and 20.9% thinking and exercised the shared SVG visor mask and use element. Visual inspection found one cyan eye pair in the same position in both views, with matching head and room framing. This is one targeted PNG sample. The 27 reference rows in the complete Studio driver verify catalog behavior.

[Studio stage and exported PNG comparison](pixel-mixed-studio.jpg)

All 259 listed served digests (92 full, 88 foreground, 79 mixed-head) matched the frozen Git files across 94 distinct paths. The tracked full driver also matched its frozen blob. The foreground QA driver has its own recorded hash. The [archive index](archive-index.json) records provenance and the full SHA manifest for 34 original files (40,159,187 bytes) under `C:\Users\splat\agent-visualizer-visual-audits\package-h\studio-final-frozen`.
