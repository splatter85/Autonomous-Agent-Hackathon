# Package D rendered and native evidence

**Windows Splatter production source** `900276b04b60e148d2acfbd8a57165160c999730`. [Independent visual/performance review and reproduction](../../../work-notes/polish-d3-visual.md).

| Evidence | Coverage |
| --- | --- |
| [Controlled sheet A](controlled-a.jpg) and [sheet B](controlled-b.jpg) | Nine ordinary work, extended work, desk and window sequences, 45 stage images, 16 boundary checks. [Original index](browser.json) and [commit binding](controlled-bound-source.json). |
| [Physical affordances](affordance-contact.jpg) | Four rooms × rest, pre-hover, actual hover and keyboard-return focus. [Capture index](affordances.json), [matched-pixel contrast](hover-pixels.json), [commit binding](affordances-bound-source.json). |
| [Calibrated motion](native-geometry-contact.jpg) | Actual VP8 presentation timestamps and 201 candidate camera crops fitted against registered room pixels. [Geometry](decoded-geometry.json). |
| [Pixel](pixel-motion.jpg), [Sonny](nexus-motion.jpg), [Atlas](atlas-motion.jpg), [C-3PO](aureus-motion.jpg) | Eight supplemental sampled seeks per film to inspect contact, framing and return. |
| [Native recording receipt](native.json) and [decoding verification](native-verification.json) | Four silent films, 3,048 decoded frames, 435 camera trace changes; original SHA-256 for each film/trace and final geometry image. |
| [Archive inventory](archive-manifest.json) | Every file under visual/, native/ and perf/, including interim native-01. Input and integration evidence are recorded separately. |
| [Performance](../performance/summary.json) | 24 unrecorded, same-machine samples against B/C and D1; full [raw frame gaps, source hashes and CDP costs](../performance/performance.json). |

The full-size original stills and WebMs remain on Splatter at `C:\Users\splat\agent-visualizer-visual-audits\polish-d2-d3-20261129`. Final films are in `native\native-02`: `pixel-work.webm`, `nexus-duck-squeak.webm`, `atlas-wrist-check.webm`, and `aureus-window.webm`. The main geometry sheet labels actual encoded frame times. Supplemental motion strip labels denote requested seek times.
