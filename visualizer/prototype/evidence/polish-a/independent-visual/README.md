# Visual and contact review

A non-author of the desk props and viewer integration reviewed their actual Chromium rendering. The reviewer authored the two gesture samplers, so their own inspection of paper and wrist movement is additional engineering evidence. Human visual acceptance and listening remain open.

Chromium 151.0.7922.34 ran at 1440 × 1050, device scale 1, with a 1026 × 578 workstation. Every response served in these runs was compared by SHA-256 to frozen source `20df416e619ea2af52b154a5d484f70e668c67f5`. The prop review covers 108 actual stage captures. The four contact sheets are cropped and enlarged to show the hands and the desk edge.

## Issues found and rechecked

| Finding in the assembled candidate | Repair | Actual rendered recheck |
|---|---|---|
| The spinning top touched the keyboard’s right edge during play. | Moved its supported position 39 scene pixels to the right and adjusted the withdrawing hand. | All four rooms show bare desk between the top and the keyboard, with the tip on the desk. |
| Atlas and C-3PO hid most of the carried top behind their fingers. | Turned the carried top about its pinched knob for the three non-Pixel rigs, then brought it upright before setdown. | At the 3.408-second presentation frame, the visible-pixel estimates for Sonny, Atlas and C-3PO rose from 59%, 40% and 44% to 66%, 61% and 76%. Pixel retained about 90%. |
| C-3PO carried both objects with the upper arm almost horizontal. | Lowered and widened the presentation pose for this character. | The upper arm slopes 23.6° below horizontal at presentation, compared with 4.9° before. The new pose shows 89% of the duck. |
| Work arriving during wrist maintenance attempted to write joint values into a frozen empty object. | Give the interrupt-return interpolation its own mutable overlay. | Five work arrivals during the actual mid-calibration pose entered work immediately, retained the return pose at 64 ms and cleared it by 416 ms. No page errors occurred. |

A pixel-coverage estimate compares renders of the actual prop, the prop hidden, and an unoccluded copy at the same transform. Each changed RGB pixel had at least one channel difference of 10. Antialiasing and background colors influence the estimate. The screenshots supplied the visual judgement.

## Contact and outcomes

The prop sequence was exercised for Pixel in the bright studio, Sonny in the study, Atlas in the observatory and C-3PO in the conservatory, including three desk finishes and three tube finishes. Each sampled grasp, lift, supported play or inspection, put-away and rest retained the expected layer ownership. The largest measured difference between the hand anchor and the actual held SVG origin was 0.000154 scene pixels. Each preview restored an empty desk, preserved work facts and left its journal unchanged.

Work began 1.712 seconds into wrist maintenance in each case. Pixel local, Sonny dispatch, Atlas split and C-3PO local each completed one result. Dispatch and split each separately registered departure and delivery. Atlas retained its separate review note. The direct C-3PO review sample retained one review sheet with zero completions, departures or deliveries. The four reading cases each emitted one inspection rustle. Direct review used its normal route without the reading dwell. Across 242 sampled holding frames the worst difference between the rendered sheet pinch and left hand was 0.000135 scene pixels.

The [visual receipt](visual-receipt.json) contains the original frame and sheet hashes, rendered registration values, cue and source evidence. The [native recordings](../native-video/native-video.json) use ordinary browser requestAnimationFrame timing and keyboard interaction. The 11.1-second motion sequences were recorded with muted output. The stills use a controlled presentation clock.
