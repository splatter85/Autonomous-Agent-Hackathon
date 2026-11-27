# Paper rolling

C9 candidate built on `e229bb8cf900d437a0da3af57169016858c23520`. The earlier dispatch animation compressed and faded a flat sheet into a stationary cylinder. The original flat and rolled art, the saved loading frame and the application's timed rolling and insertion phases supplied the starting geometry.

During the existing 850 ms roll, an angled edge travels across the sheet from the back toward the viewer. The robot's near hand leads the curl. A clip follows this edge, consuming printed marks and handwritten strokes as the paper winds. The visible leaf keeps its vertical scale. Its projected width and position settle as the shaded roll grows. The right rim exposes the inner turn. The model remains a fixed-camera projection of the prop. `setPaperShape` touches only the drawing inside the prop.

The reviewed scene source is `visualizer/prototype/scene.js`, SHA-256 `d14aeb3b3f96b0330ddae7abb7ad443eeff595380adfa4c4938cb96b58ce44de`. The public methods, prop origin, handoff path and loading registration are inherited. The browser reviewer measured a subpixel offset in the first candidate. The final roll now reaches the original identity transform continuously. Its body spans x −31 to 31 and y −5 to 5. The right rim reaches x 33 before stroke width.

## Verification

- Instantiated the production scene and added handwriting with its public ink API. Inspected nine isolated Inkscape renders spanning 0 to 100 percent. Near the middle, the edge progressively covers the printed rules while handwriting remains visible on the lower sheet. The last views show the paper wound into a short cylinder. The [nine-step contact sheet](../evidence/paper-roll-c9.png) renders scene `d14aeb3b3f96b0330ddae7abb7ad443eeff595380adfa4c4938cb96b58ce44de` and has SHA-256 `a3114e3c63b754d48fbbab356f20891452c1f4c27ea13ef1d1cd9f45031c0daf`.
- Compared the complete old and new flat paper at 334 × 186 pixels with matching handwriting and background. Every pixel agrees. NaN, infinite and negative progress produced the same flat result. Oversized progress produced the same completed result.
- Compared progress 0.00001 against flat and 0.99999 against fully rolled. No pixel changed by more than 12 levels in any 8-bit channel. The mean largest-channel differences were 0.00687 and 0.00565 respectively.
- Swept 1,001 normalized progress positions. The prop's world transform stayed fixed, every drawing coordinate was finite, and movement of the six measured roll points peaked at 0.05738 scene pixels per 0.001 progress step. The host's reduced-motion path applies progress 1 directly.
- Windows Node syntax verification, 42 prototype tests and the scoped Git whitespace check passed on the candidate. The isolated scene render checks drawing geometry. The separate integrated browser review covers the animated hand and carrier.

The independent reviewer exercised the final scene in Chrome with normal and reduced motion. At the carrier-alignment event the flat sheet was hidden, the roll was visible, the left hand owned it and its internal transform was exactly `[1,0,0,1,0,0]`. The measured silhouette including the outline was x −31.7 to 33.7 and y −5.7 to 5.7. Reset reproduced the original flat pixels. The reviewer closed the endpoint finding on this SHA.
