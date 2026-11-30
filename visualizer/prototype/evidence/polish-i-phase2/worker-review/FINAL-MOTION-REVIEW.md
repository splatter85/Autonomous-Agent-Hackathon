# Independent review of solo movement and writing contacts

Reviewed on Splatter against source `b021dd4961e4768822f4d1619549cc0f617c0629`, headed Chromium 156.0.8078.4. The reviewer authored the lighting module and the writing witness. Other authors own the cast choreography, Worker motion, scheduler, compositor and film capture. Source-pinned ordinary admission, paired rig measurements and directly inspected film serve different purposes.

## Five solo films

I inspected **all 2,762 consecutive focal frames** in native presentation order, including the empty lead-in and exit. For each film I also inspected the full-width travel lane on every frame from 0 through 120 and 420 through the last frame. Full-resolution foot crops cover frames 156–167 in all five films and 322–333 in both walker films, 84 source-pixel images altogether. Each compressed viewing copy is in the [qualification films](../qualification/films/). Raw WebMs, original frames and per-paint geometry are in `%USERPROFILE%\agent-visualizer-visual-audits\package-i-phase2\b021dd4\films\<key>\` on Splatter.

| Key and seated Worker | Dancer | Reviewed frames | PTS (s) | Original WebM SHA-256 |
| --- | --- | --- | --- | --- |
| solo-pixel, Bright | Spool | 0–554 | 0–22.16 | 13fabf6f1673ba7f55cf4efedff094b60a1bd5915d143b0e92491bbb113c11d4 |
| solo-nexus, Study | Spool | 0–553 | 0–22.12 | 290844cbba213894e2a783a1b173963ddfb16ed469a3316b1af63c5d78a9e520 |
| solo-aureus, Conservatory | Spool | 0–555 | 0–22.20 | 1b0c2400f7c354a7aa11e859900542292352c58417ba498e32b7b0140b7c159e |
| solo-lark-nexus, Study | Lark | 0–551 | 0–22.04 | 4fbc2c3f5b3cf8e0704ebe9a6dbf7afe66e788b7f72f6a920529b9a219f08e98 |
| solo-pip-aureus, Conservatory | Pip | 0–544 | 0–21.76 | 7688b19af4d2e530e800fc32eee5681ae08b5bcf3e0f377ef84ae110abc257e7 |

The canonical seed casts Spool in three distinct seated offices. Spool travels through the masked room, settles in the right aisle and goes from folded arms into an open two-arm reach and a directional point. The body tips and turns over the two tires. The last held point releases into the return trip. Foreground equipment and the seated Worker naturally hide sections of the entrance and exit. In the Study the brass ornament briefly lines up behind the visor. Spool's working arms, body and tires remain distinguishable. The warm light is gentler against Bright's paneling. Study and Conservatory show the narrow colored floor rim more distinctly.

Each moving wheel changed hub rotation on all 733, 759 and 764 qualifying samples respectively. The painted tire and actor floor registration differed by 0 px. The native crops show both tires at the visible desk/floor lip, clearing the skirting defect seen in the [first candidate](FIRST-CANDIDATE-DIAGNOSTICS.md).

Lark has a long shin and pale toe. Pip's shorter shoe rocks over a bent knee. Their support and swinging foot exchange while the torso changes direction. Median smaller shoe displacement between qualifying adjacent painted samples was 0.010 px for both. Pip's largest was 0.906 px in 762 qualifying samples. Lark's largest was 10.851 px in 702, spanning a 129.9 ms sampling gap during the fast entrance at beats 4.47–4.59. The film shows a brief uneven capture cadence as Lark crosses behind the arm toward dispatch. I inspected source frames 55–82 there. At 121 evenly spaced subdivisions of that exact seeded interval, the production score reproduced both recorded root x coordinates (967.071 and 989.939), exchanged support and kept smaller per-substep shoe motion below 0.00176 px. The worst two-frame statistic includes an intervening stance change. Each of the five geometry streams reported zero depth-order violations.

![Native wheel and shoe crops in adjacent original frames](b021dd4-solo-contact-windows.jpg)

## Ordinary admission during real local writing

A deterministic ordinary session selected `worker-answer` on the actual decoded `worker-answer-pulse` deck. The local demonstration used the eight-pass long-work setting. The witness observed multiple actual thinking/writing passes and stopped the cycle after both answers. The witness controls the authored audio fixture, normal display toggles, selected seed and enabling time for office entertainment. The production scheduler chose the occurrence, and the production desk advanced the held pen and ink. The analysis measured 116.999927 BPM at confidence 0.985435 on `deck-1`. The response rows have `synthetic:false` and identify the same playing deck.

| Answer | Real score beat | Cue amount | Corresponding shoulder lift, scene units | Ink segments | Nib in paper-local units |
| --- | ---: | ---: | ---: | ---: | --- |
| Left | 11.1323 | 0.5294 | 1.5830 | 340 | (4.617, −14.379) |
| Right | 12.3379 | 1.0000 | 1.7400 | 354 | (13.582, −17.405) |

These are the largest observed eligible lifts for each side. There were 14 left and 22 right qualifying observations with a held pen, a landed nib inside the paper face and positive ink. The ordinary video includes the initial page reload, the intake/reading sequence and several thinking-to-writing transitions. I inspected **every frame 0–1137** in order at the recorded 25 fps using consecutive room/Worker crops, plus original-size hand/pen/shoulder frames 1032–1047, 1050–1065, 1068–1083 and 1086–1101. In these close details the nib descends onto the sheet, follows the drawn line, changes direction and continues to work while the rear performers move. The work shoulder response is small at normal scale. The painted transforms below distinguish it from the much larger purposeful hand movement. The screenshot and audio score clocks have distinct origins; the table uses the native score log.

[Ordinary writing video](b021dd4-ordinary-writing.mp4) · [Original source hashes and paired geometry receipt](b021dd4-writing.json)

![Four consecutive source frames per selected pen-work window](b021dd4-ordinary-pen-detail.jpg)

The raw 18,447,880-byte WebM SHA-256 is `f62ee15c1e590721c7d8ebcf0c962c2586d13a2ae16e42dcaa62026020b2ddb5`. The 1,153,419-byte MP4 retains every original presentation timestamp from 0 to 45.48 s. Its SHA-256 is `55d4af7634771a94d9595025a2290c60a59a4651b10a8389ebd00dce9cd4d3ee`. Raw recording and telemetry remain in the audit directory's `writing` folder. The witness verified 92 served file digests against the source commit.

## Four paired writing rigs

Each controlled pair advances two actual Studio work cycles on the same timeline. The comparison page uses the normal working groove. The other page supplies the production score's left/right cue to that groove at landed writing. These pairs isolate the cue's mechanical effect across all four seated Workers. The linked JSON contains paired on/off hand, pen and paper matrices. There are twenty qualifying measurements per rig.

| Worker | Left / right shoulder separation (CSS px) | Max hand matrix difference | Max pen or paper matrix difference | Max wrist/grip movement (CSS px) | Max measured link-length difference (CSS px) |
| --- | --- | ---: | ---: | ---: | ---: |
| Pixel | 1.118 / 1.162 | 0.0000643 | 0.000210 | < 0.000001 | 0.0000516 |
| Nexus | 1.305 / 0.872 | 0 | 0 | < 0.000001 | < 0.000001 |
| Atlas | 1.305 / 0.786 | 0 | 0 | < 0.000001 | < 0.000001 |
| Aureus | 1.595 / 0.960 | 0 | 0 | < 0.000001 | < 0.000001 |

The active shoulder and elbow visibly articulate in the rig coordinates while both hands keep their work targets. Pixel's maximum change in nib position relative to the page was 0.000210 local units. The other three page-relative differences were zero. The ordinary campaign witness was Pixel. These four separate pairs establish the contact behavior for the other artwork and rig geometries.
