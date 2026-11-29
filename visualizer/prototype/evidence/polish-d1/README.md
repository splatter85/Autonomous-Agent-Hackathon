# D1 evidence index

Qualified scope: P34 automatic cinematic closeups. This is a Windows Splatter D1 checkpoint; P40/D2 and combined D3 remain separate. [Closeout](../../work-notes/polish-d1-closeout.md) gives behavior, limits and independent review. [Source integrity](source-integrity.json) pins all 67 unique served resources and the final QA harnesses. The [publication receipt](publication.json) records the tested implementation checkpoint after Git publication; the final records-only successor is separately verified remotely.

## Final receipts

| Evidence | Result |
|---|---|
| [Unit output](unit-tests.txt) | 205/205 passing |
| [Integrated browser](browser.json) | 9 sequences, 45 originals, 16 checks |
| [Lifecycle/mobile edges](lifecycle-edges.json) | 6 checks, including trusted touch and OS reduced motion |
| [Independent defect regressions](defect-regressions.json) | 4 checks; raw SVG, Director, Continuity and actual failed art/retry |
| [Native recordings](native.json) | 4 videos, 435 rendered phase/rectangle changes |
| [Decoded native geometry](decoded-geometry.json) | Encoded frame times and measured scale, independent of browser clock offset |
| [Paired Windows performance](performance.json) | B/C-D1-D1-B/C, 2,164 intervals, approximately 60 FPS, max 16.8 ms |
| [Actual artwork-loss review](active-art-loss.json) | Same-frame reset, suppression and normal Retry, no fact/journal changes |
| [Full retained archive](archive-manifest.json) | 160 files, 48,827,574 bytes, SHA-256 for every file |

Full archive: `C:\Users\splat\agent-visualizer-visual-audits\polish-d1-20261129`. Native trace JSONs are also copied here. The four full VP8 files remain under native-02, with hashes in native.json and the full manifest. Initial controlled-01, partial native-01 and pixel-blend-01 comparison are preserved. The **superseded native-02/native-contact.jpg and decoded-media.json have incorrect phase/time labels**; use only decoded-geometry.json and native-geometry-contact.jpg for calibrated native phase evidence. This correction is QA01 in the defect record.

## Reviewed rendered selections

![Pixel settled writing closeup](pixel-writing.jpg)

![Pixel and Sonny controlled transitions](controlled-sequences-a.jpg)

![Atlas, C-3PO and extended Pixel controlled transitions](controlled-sequences-b.jpg)

![Native video frames calibrated by measured room geometry](native-geometry-contact.jpg)

The controlled sheets label actual app samples; the native sheet uses decoded video timestamps and measured background geometry. A contact sheet is sampled visual evidence. Continuous recordings and their native presentation traces provide the timing record. The original artwork and source-defined activity remain unchanged.

The repository copy of decoded-geometry.json normalizes CRLF to LF only; parsed JSON was checked equal. source-integrity.json records both hashes, and the full archive manifest continues to identify the untouched native original.
