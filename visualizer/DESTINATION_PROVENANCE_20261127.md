# Destination provenance, November 27, 2026

**All 24 copied code files and the copied npm test configuration have a first recorded Git introduction after noon Central.** Their destination Windows creation times also fall after the cutoff. The earliest recorded source introduction was **3:09:38 p.m. CST**. Noon CST on this date equals 18:00:00 UTC.

The source was `splatter85/Autonomous-Profit-Lab` at `0465bdd5288a08b89a5e2852b8a9f0c9af7f1984`, component tree `c69ff848b6df3ff072bae88d705f13d7dcade531`. The destination was the `visualizer/` folder in the Windows worktree `C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-20261127`, created from `splatter85/Autonomous-Agent-Hackathon` base `254ce3763a576bab03ec135d918f0e7016ad2e5f`. This audit observed the destination before its first component commit.

At 22:42:57 UTC an independent read compared all **141 copied files** with the source Git tree. Their relative path sets matched exactly. For every file the destination byte count and SHA-256 matched the transfer manifest, and the Git blob ID calculated directly from the destination bytes matched the committed source blob. The release transfer manifest’s SHA-256 is `70c1c494d1f8c2ca4b2828701c10536abdeae67aef15c6d80b4272a76496bdf0`. The owner normalized its line endings to LF after the byte audit. Reconstructing the original line endings reproduced the original digest `f66379d52902c5c2857ad85700cb982db5f7f5fc3a5fd5e05d61a0e65f80d769`. The two serializations parse to identical metadata and 141 file records. The manifest includes individual digests and native creation times. [Transfer manifest](TRANSFER_MANIFEST_20261127.json)

## Per-file date checks

Each source path yielded one first addition using `git log --follow --diff-filter=A` through the non-shallow source repository. Author and committer timestamps agree. The Windows column records `CreationTimeUtc` read from the transferred file and independently compared with its manifest entry. All times below are November 27, 2026.

| Copied file | First APL commit | First Git time, CST | Destination creation, UTC |
| --- | --- | --- | --- |
| `assets/continuation-20261127/cast-and-room/build-art.py` | `9330bbccc64d` | 16:03:54 | 22:40:12.8216967 |
| `prototype/app.js` | `366af00ebfe5` | 15:09:38 | 22:40:13.2320430 |
| `prototype/cast-rig.js` | `9330bbccc64d` | 16:03:54 | 22:40:13.2604332 |
| `prototype/environment.js` | `9330bbccc64d` | 16:03:54 | 22:40:13.2840278 |
| `prototype/grips.js` | `9330bbccc64d` | 16:03:54 | 22:40:13.5143347 |
| `prototype/index.html` | `366af00ebfe5` | 15:09:38 | 22:40:13.5273486 |
| `prototype/motion.js` | `76a677b97af9` | 16:15:02 | 22:40:13.5373484 |
| `prototype/motion.test.mjs` | `76a677b97af9` | 16:15:02 | 22:40:13.5403471 |
| `prototype/observations.js` | `76a677b97af9` | 16:15:02 | 22:40:13.5520667 |
| `prototype/observations.test.mjs` | `76a677b97af9` | 16:15:02 | 22:40:13.5680715 |
| `prototype/package.json` | `366af00ebfe5` | 15:09:38 | 22:40:13.5785942 |
| `prototype/personality.js` | `76a677b97af9` | 16:15:02 | 22:40:13.5815960 |
| `prototype/personality.test.mjs` | `76a677b97af9` | 16:15:02 | 22:40:13.5955957 |
| `prototype/pixel-head.js` | `366af00ebfe5` | 15:09:38 | 22:40:13.5995968 |
| `prototype/pixel-rig.js` | `366af00ebfe5` | 15:09:38 | 22:40:13.6025976 |
| `prototype/preview-state.js` | `366af00ebfe5` | 15:09:38 | 22:40:13.6193268 |
| `prototype/preview-state.test.mjs` | `366af00ebfe5` | 15:09:38 | 22:40:13.6243252 |
| `prototype/qa/choreography-check.mjs` | `76a677b97af9` | 16:15:02 | 22:40:13.6343276 |
| `prototype/qa/motion-contract.html` | `76a677b97af9` | 16:15:02 | 22:40:13.6478339 |
| `prototype/qa/narrow.html` | `366af00ebfe5` | 15:09:38 | 22:40:13.6621896 |
| `prototype/qa/render-dispatch.mjs` | `76a677b97af9` | 16:15:02 | 22:40:13.6659272 |
| `prototype/scene.js` | `366af00ebfe5` | 15:09:38 | 22:40:13.6844341 |
| `prototype/styles.css` | `366af00ebfe5` | 15:09:38 | 22:40:13.7003678 |
| `prototype/work-list.js` | `bdbbe737505c` | 16:37:43 | 22:40:13.7093780 |
| `prototype/work-list.test.mjs` | `bdbbe737505c` | 16:37:43 | 22:40:13.7128856 |

## Destination checkout configuration

The transfer owner added one destination-only configuration file, `.gitattributes`, to preserve the transferred bytes during future Windows checkouts. Its only active pattern is `* -text`, scoped to `visualizer/`. Its native creation time was **22:42:24.0555843 UTC** on November 27, 2026, and its SHA-256 was `638beb91f3adddef34073c96b9c09f8bc5e9cc4566ccc6ba4a31f21f72354e25`. The total audit covers 25 copied code/configuration files and this one destination-only configuration file.

The Git dates record this repository’s first inclusion of each source path. The Windows dates record creation of these particular copies. Earlier untracked drafts or the precise time lines were typed cannot be dated from either source. Images were exempt from the code-date requirement and were included in the transfer integrity check. This report records provenance for these files and makes no contest eligibility determination. [Source provenance](CODE_PROVENANCE_20261127.md)
