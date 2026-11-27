# Visualizer code provenance, November 27, 2026

The cutoff is **12:00 p.m. Central Standard Time on November 27, 2026**, equivalent to **18:00:00 UTC**. Across the 22 tracked JavaScript, HTML, CSS and Python files in the Visualizer component at the C6 revision below, every first recorded Git introduction and every observed Windows checkout creation time falls after that cutoff. The earliest recorded introduction is **3:09:38 p.m. CST (21:09:38 UTC)**, three hours, nine minutes and 38 seconds after noon.

## Evidence boundary

The Git source is `splatter85/Autonomous-Profit-Lab`, component `docs/contests/AGENTWARE-2026/Agent Visualizer`, at `363744e52eefb39f809c0de6910829ea4ab6260a`. The read-only native checkout is `C:\Users\splat\source\repos\apl-visualizer-motion-20261127`. The inventory includes the art-processing script, tests, development UI and QA harnesses as well as the browser modules. Images are exempt under the owner's instruction. The separate generated media, JSON data and prose are outside this code-file inventory.

For each tracked path I searched the complete, non-shallow local ancestry at the stated commit with `git log --follow --diff-filter=A`. Each path yielded one introduction. The author and committer timestamps agree for each row. The Windows column comes from PowerShell's `Get-Item -LiteralPath` and `CreationTimeUtc`, read from the named native worktree. These are two different observations. The commit records when this repository included the path. The Windows time records when its current checkout copy was created. Neither field establishes when the first keystroke occurred or the origin of any untracked draft. No timestamp or Git history was altered for this audit.

| First introduction commit | Author time, CST | Committer time, UTC | Files |
| --- | --- | --- | ---: |
| `366af00ebfe5a3442a39e617d2bbc444b3a94dfc` | 15:09:38 | 21:09:38 | 9 |
| `9330bbccc64d32ba2624faa16b03b3de76b82e1a` | 16:03:54 | 22:03:54 | 4 |
| `76a677b97af97e5d6f1acd41585a97dcde58b475` | 16:15:02 | 22:15:02 | 9 |

## Per-file observations

All dates in this table are November 27, 2026. Paths are relative to the component. Times retain the precision of each source.

| Code file | First commit | First Git time, CST | Native checkout creation, UTC |
| --- | --- | --- | --- |
| `assets/continuation-20261127/cast-and-room/build-art.py` | `9330bbccc64d` | 16:03:54 | 22:07:26.6681193 |
| `prototype/app.js` | `366af00ebfe5` | 15:09:38 | 22:15:05.0094468 |
| `prototype/cast-rig.js` | `9330bbccc64d` | 16:03:54 | 22:07:26.6926315 |
| `prototype/environment.js` | `9330bbccc64d` | 16:03:54 | 22:07:26.6926315 |
| `prototype/grips.js` | `9330bbccc64d` | 16:03:54 | 22:07:26.6926315 |
| `prototype/index.html` | `366af00ebfe5` | 15:09:38 | 22:15:05.0214094 |
| `prototype/motion.js` | `76a677b97af9` | 16:15:02 | 22:15:05.0214094 |
| `prototype/motion.test.mjs` | `76a677b97af9` | 16:15:02 | 22:15:05.0219312 |
| `prototype/observations.js` | `76a677b97af9` | 16:15:02 | 22:15:05.0224448 |
| `prototype/observations.test.mjs` | `76a677b97af9` | 16:15:02 | 22:15:05.0224448 |
| `prototype/personality.js` | `76a677b97af9` | 16:15:02 | 22:15:05.0229669 |
| `prototype/personality.test.mjs` | `76a677b97af9` | 16:15:02 | 22:15:05.0234811 |
| `prototype/pixel-head.js` | `366af00ebfe5` | 15:09:38 | 21:47:27.8714405 |
| `prototype/pixel-rig.js` | `366af00ebfe5` | 15:09:38 | 22:07:26.6943539 |
| `prototype/preview-state.js` | `366af00ebfe5` | 15:09:38 | 22:15:05.0240019 |
| `prototype/preview-state.test.mjs` | `366af00ebfe5` | 15:09:38 | 22:15:05.0240019 |
| `prototype/qa/choreography-check.mjs` | `76a677b97af9` | 16:15:02 | 22:15:05.0245200 |
| `prototype/qa/motion-contract.html` | `76a677b97af9` | 16:15:02 | 22:15:05.0250418 |
| `prototype/qa/narrow.html` | `366af00ebfe5` | 15:09:38 | 21:47:27.8729465 |
| `prototype/qa/render-dispatch.mjs` | `76a677b97af9` | 16:15:02 | 22:15:05.0250418 |
| `prototype/scene.js` | `366af00ebfe5` | 15:09:38 | 22:15:05.0260443 |
| `prototype/styles.css` | `366af00ebfe5` | 15:09:38 | 22:15:05.0265463 |

## Clean work-list interface staging

The following paths were present in the development staging directory by November 27, 2026 at 22:25:35 UTC. The source filesystem reports these birth times through `stat %w`. None of the three paths appears in the C6 Git tree. The outer HTML file is a static preview redirect. Its inclusion in a distribution depends on the final package manifest.

| Staged path | Staging file birth, CST | Staging file birth, UTC |
| --- | --- | --- |
| `index.html` | 15:44:45.283864167 | 21:44:45.283864167 |
| `prototype/work-list.js` | 16:24:21.217682921 | 22:24:21.217682921 |
| `prototype/work-list.test.mjs` | 16:24:55.492035644 | 22:24:55.492035644 |

## Rechecking another copy

Use the component's committed inventory for the chosen release revision. Read the destination's native creation times separately after copying and match each file's bytes to its source. A move, copy, extraction or checkout can create a later filesystem timestamp while preserving earlier source bytes and Git history. The table above is a date audit of the identified component at C6. Contest eligibility and a complete independently built contest entry require separate evidence.
