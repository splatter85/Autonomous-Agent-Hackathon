# G6 Studio and ordinary-viewer verification

Native Chromium rendered the installed Windows working tree through a private loopback server. The driver exercised the Studio's public forward-capture transport and the normal viewer's lifecycle controls. All 32 Studio marks and nine ordinary-viewer interruptions passed. The JSON receipt includes the exact tested source hashes, observed timestamps, source facts, screen landmarks and captured metadata.

| Worker and room | Casing pixels at 1,970 ms | Count-display pixels at 5,000 ms | Left / right chain pixels at 5,000 ms |
| --- | ---: | ---: | ---: |
| Pixel, Bright | 95 | 766 | 183 / 191 |
| Nexus, Study | 90 | 766 | 201 / 525 |
| Atlas, Observatory | 86 | 766 | 349 / 429 |
| Aureus, Conservatory | 90 | 767 | 139 / 255 |

Each run advanced continuously to 1,880, 1,970, 2,050, 3,300, 5,000, 12,300, 13,000 and 13,800 ms. The board remained on screen after the Worker’s four-second routine. At the sampled frame cadence, the board spent 802 ms descending, 10,010 ms holding and 748 ms retracting. Both chain ends matched their moving case lugs with zero measured screen-coordinate error. The last mark captured the stowed state. Pixel counts measure a same-frame screenshot difference with the relevant drawing temporarily hidden after a capture.

The ordinary viewer completed four occurrences. The variants cycled 0, 1, 2, 0 and the tab count advanced to 1, 2, 3, 4. One occurrence ran with sparse 113 ms samples. Stopping a later run before the event left the count at four. Stop during the normal hold, Stop late behind the ceiling trim, replacement, reduced motion, document hiding, room change, Office Life off and cast change all cleared transient art. A separately attached synthetic source published current working item `g6-task` during the board hold. The viewer adopted the task and removed the board, event witness and transient art while retaining the observed count of one.

The four JPEGs are contact sheets from the specified Worker and room pairs. This driver checks those four pairs. The art review separately covers all room, Worker and headwear combinations. The source packet in the takeover check came from a local synthetic fixture.

- Driver from `visualizer/prototype`: `qa/polish-g-desk-pop-review.mjs`.
- Results and source pins: `receipt.json` (SHA-256 `32cfa143e8da27cb0c221b1ec21c116d4963c139faa01689d70fe2e158402d58`).
- Rendered sheets: `pixel-desk-pop.jpg`, `nexus-desk-pop.jpg`, `atlas-desk-pop.jpg`, `aureus-desk-pop.jpg`.
