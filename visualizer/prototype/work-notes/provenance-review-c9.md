# C9 independent provenance review

## Implementation candidate

The independent run completed on **November 27 at 23:12:06 UTC** against Hackathon commit `899342662a3bf7c378f38d55b2c4449bd7b0c2d7`. All **160 committed component paths** matched their native working-copy SHA-256. Each of the 27 code/configuration rows and 78 art/evidence rows includes the APL, initial import and candidate hashes where the file existed, the full source/introduction/change commits and dates, the original transfer creation observation, and the separately measured native creation and last-write timestamps.

| Candidate comparison | Result |
| --- | --- |
| Code and configuration | 25 code files and two configuration files. Of the 26 initial-import code/configuration paths, 21 retain identical bytes and five have post-import changes. The new provenance audit utility first enters Git at 23:10:53Z. |
| Changed imported code | At 23:05:04Z, `7866e3f048d1c2bd5c0762781be074a90d3afd32` changes the observation reducer, work-list projection and their two tests. At 23:10:53Z, `899342662a3bf7c378f38d55b2c4449bd7b0c2d7` changes the paper rendering in `scene.js`. |
| Code/configuration copy observations | The 25 APL code/configuration source paths have native creation times between 21:47:27.8714405Z and 22:37:59.0583042Z. All 27 candidate paths have native creation times between 22:40:12.8216967Z and 23:02:23.9848423Z. |
| Artwork and evidence | All 42 imported artwork rasters and 27 imported evidence files match the original APL bytes. The nine new files are eight native browser evidence images and the paper-roll comparison. All enter Hackathon Git at 23:10:53Z. |
| Transfer receipt | The original manifest remains byte-identical to the recorded SHA-256 below. Its original 141-file scope is preserved. |

[Candidate code/configuration CSV](../../provenance/code-and-config-8993426.csv) · [Candidate art/evidence CSV](../../provenance/art-and-evidence-8993426.csv). The code/configuration CSV SHA-256 is `48b25661ff35fb288d094fb50b91a472964d9b3a3d1d43c91fdf1974930d1487`. The art/evidence CSV SHA-256 is `2d92cd7e5c8ca2acca9d8cc1bf2588b5c206f04a141f65267b191bd3692d9745`. These CSVs and the narrative are later evidence for the pinned implementation.

## Imported candidate

The comparison pins APL revision `0465bdd5288a08b89a5e2852b8a9f0c9af7f1984` and Hackathon import `e740ee8a1ba0e577af830e73bcc606448b140695`. Both inspected repositories have full local ancestry. The original [transfer manifest](../../TRANSFER_MANIFEST_20261127.json) inventories 141 APL files and retains SHA-256 `70c1c494d1f8c2ca4b2828701c10536abdeae67aef15c6d80b4272a76496bdf0`. Each APL blob agrees with its recorded SHA-256. The committed import has 144 files. All 24 code files, the npm test configuration and all 69 artwork/evidence files match their corresponding APL blobs.

The single change to a copied file between the two frozen trees is an 11-line C8 append to `CHECKPOINTS.md`. The other 140 canonical blobs are identical. The three destination additions are the transfer manifest, destination provenance and `.gitattributes`.

The [code and configuration observations](../../provenance/code-and-config-e740ee8.csv) and [art and evidence observations](../../provenance/art-and-evidence-e740ee8.csv) report full source/destination commits, Git byte hashes, native file creation and last-write times, native byte hashes and the previously recorded post-transfer creation time. Git times have explicit offsets. Native and transfer times are UTC. The capture completed at 23:03:38 UTC on November 27. In an earlier independent capture completed at 22:57:19 UTC, all 141 destination creation times still agreed with the original transfer receipt to the 100 ns precision of Windows. The destination working copy of `prototype/observations.js` was undergoing further development, and the APL working copy had its own later C8 entry. Committed hashes select the frozen baseline even when native working bytes differ.

| First APL addition, November 27 UTC | Files including npm configuration | Commit |
| --- | ---: | --- |
| 21:09:38 | 10 | `366af00ebfe5a3442a39e617d2bbc444b3a94dfc` |
| 22:03:54 | 4 | `9330bbccc64d32ba2624faa16b03b3de76b82e1a` |
| 22:15:02 | 9 | `76a677b97af97e5d6f1acd41585a97dcde58b475` |
| 22:37:43 | 2 | `bdbbe737505c670e22bc0d501fe12aeb1787ee75` |

Git records the first inclusion of a tracked path. File creation measures the particular checkout copy. Earlier drafts and the first writing of a line cannot be independently dated by either. A separate search of local refs found no exact matches for the 141 transferred blobs among 16,675 objects reachable from pre-kickoff APL commits. No pre-kickoff commits were reachable in the inspected Hackathon repository.

## Artwork

The imported tree contains 42 design/production rasters and 27 screenshots or motion evidence files. I independently matched the original seven SHA-256 entries in the asset register, all 25 rows of the recovery/art manifest, all 12 source-upload checksums and all eight registered production-asset byte counts and digests against canonical APL blobs. All original timestamps below refer to embedded or repository records. Generating a derivative during the build preserves its dependency on earlier source material.

| Source group | Count | Origin evidence |
| --- | ---: | --- |
| Supplied character references | 4 | Original attachment names and hashes in the asset register. No standard embedded creation time was found in these copies. Original generation and redistribution rights are undocumented. |
| Supplied room references | 2 | Both PNGs contain an OpenAI ChatGPT/gpt-image C2PA created-action claim on November 27. The twin-tube image records 18:09:40.928612870Z and teal-library/sky-studio records 18:09:42.072260259Z. |
| Generated review-pile concept | 1 | Design-session generator record and embedded created-action time 18:26:50.553906958Z. All seven original art paths first enter APL at 18:45:13Z. |
| Recovered owner uploads | 12 | Exact bytes, original filenames and roles in the recovery manifest. No standard embedded creation times were found. These include the seated bodies, Pixel arms, chair and room imagery used by the application. Pre-upload generation time and redistribution terms remain undocumented. |
| Generated expression and head studies | 13 | Embedded created-action times range from 20:20:09.081343283Z to 20:30:37.369740590Z. The generation records retain 11 exact requests, the briefs for two other outputs, and three superseded studies. The 12 uploads and 13 studies enter APL at 20:35:51Z. |
| Cast/room continuation and grip proof | 10 | A new study wall carries a created-action time of 21:47:21.132555317Z. The other nine are derived images or review renders. Their paths enter APL at 22:03:54Z. |
| Prototype evidence | 27 | Browser captures and deterministic rig renders are identified by the evidence guide. Each file's digest and first Git introduction appear in the CSV. |

The embedded claims were extracted from the PNG Content Credentials block. This inspection did not validate the signatures or their trust chains. The absence of a timestamp in a supplied image leaves its original creation date unknown. A current implementation dependency is especially important for Aureus. The sprite sheet and portrait use pixels from the supplied brass character photograph. Atlas and Nexus use the recovered seated candidates. The registered study reuses the bright room's workstation geometry and pixels. See the [asset register](../../ASSET_REGISTER.md), [upload manifest](../../assets/recovered-20261127/recovered-assets-manifest-20261127.json), [generation records](../../assets/generated-20261127/GENERATION_RECORDS_20261127.json), [cast registration](../cast-registration.json), [cast and room notes](astra-cast-rooms-20261127.md) and [evidence guide](../evidence/README.md).

## Published rules

The organizer's November 26 brief fixes the build window at **November 27, 18:00 UTC through November 30, 18:00 UTC**. Rule 7 requires project code to be written during the window, disqualifies pre-kickoff committed project code and expressly allows advance planning documents, prompt sketches and stack selection. The official FAQ permits existing frameworks and excludes a pre-existing entrant project or a renamed existing agent. Neither publication explicitly classifies advance production art or promises redistribution rights for supplied images. The public text therefore leaves official eligibility of pre-kickoff artwork unresolved. The source archive and runtime asset dependencies permit an asset-specific review. [Official brief, Rules and Timeline](https://www.agentwarehack.com/brief/) · [Official event rules and FAQ](https://www.agentwarehack.com/)

## EUTONOS development tooling

The repository-level `tools/eutonos_project.py` is a launcher generated by the existing EUTONOS framework. Its first local Hackathon commit is `8bf4686ec79e8446537b336ffd823a9b4be9ab78`, November 27 at 22:33:51Z. Its committed SHA-256 is `a320dbe7d386909a87245cb9cf74fce201d0e954188b4500c0c8d5d45eb8fb2c`. The installed EUTONOS generator `src/eutonos/adoption.py::_wrapper` reproduced this digest from the project's five selected modules. Its function source matched EUTONOS revision `350fbb7b24cb75e8f7022d53592c5225d0753d2c` recorded on November 22 at 15:53:04Z. The generator function and launcher constants extracted from that November 22 Git blob also reproduced the complete committed launcher byte for byte. The native Windows copy's CRLF serialization yielded SHA-256 `9f9521aabd91c4fa9e8f98e91feed32c259c2df08ec63507b67e3464c6a3e1eb`. The launcher and installed development framework are pre-existing tooling, distinct from the Visualizer implementation.

## Reproduction

Run [audit.py](../../provenance/audit.py) with Python 3.12 or later and Git. Supply `--source` and `--destination` for the two native checkouts, a full commit identifier for `--candidate`, and a new directory for `--output`. It reads exact Git objects, path introductions and current native copies and writes CSVs to that new directory. A new observation of working files may differ from the historical transfer even when the chosen commit matches. The existing manifest remains the original copy receipt.

## Owner checkout at published merge e5176b7

At **23:37:43 UTC on November 27**, the native audit finished reading the owner-facing `Autonomous-Agent-Hackathon` checkout under the Autonomous Profit Lab desktop folder. The clean checkout at `e5176b7da53e844d768ba054a0680fa00936be02` matched all **164** tracked component blobs. All **27 code/configuration files and 78 art/evidence files** retained their exact paths, blob IDs and SHA-256 values across `8993426`, `2fec5cb` and this published merge. Each of those 105 files had a different native creation time in the owner checkout than its isolated implementation copy.

| Owner checkout observations, November 27 UTC | Earliest native creation | Latest native creation | Earliest native last write | Latest native last write |
| --- | --- | --- | --- | --- |
| 27 code/configuration files | 22:48:41.3418131 | 23:30:26.1860437 | 22:48:41.3428135 | 23:30:26.1860437 |
| 78 artwork/evidence files | 22:48:41.3518842 | 23:30:26.1800384 | 22:48:41.3563910 | 23:30:26.1800384 |

The [owner code/configuration CSV](../../provenance/code-and-config-owner-e5176b7.csv) and [owner art/evidence CSV](../../provenance/art-and-evidence-owner-e5176b7.csv) record the individual owner timestamps in the `candidate_native_*` columns, the isolated implementation copy in `isolated_candidate_native_*`, and the original isolated transfer receipt in `transfer_creation_utc` where available. The respective CSV digests are `9f19ffe5125b918b4594035f3e3aca4e5cccb4d8cc81fc43946d2fa637f5c1f4` and `ea96d5639e9efa223bdbe30c47989ba2c8a3481bf16307a6026df1bd0465a44d`. These are measurements of the named physical copies. The original creation uncertainties for supplied images remain those documented above. The later `owner-launch-c9/smoke.json` observed in the isolated worktree falls outside the published merge's inventory.
