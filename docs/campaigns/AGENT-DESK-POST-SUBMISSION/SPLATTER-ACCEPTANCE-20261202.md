# December 2: Splatter post-contest installation and acceptance

**Candidate tested:** post-submission/guided-installer `33eb52a5c00595d825e34adec61ead4b6a3dfc74`; guided ZIP SHA-256 `c36ed260c2c3734c295cb346e91537664cee9875802e569de557ee0309f323d5`; Viewer manifest SHA-256 `85d758f59455bca23625a8c54a81667d96e974ad056696cfdf903564e2c0c8fa`. The exporter verified 445 archive entries. Independently rehashed all 444 payload files after extraction; the remaining entry is the outer manifest. No contest archive, judge checkout, live desk data or public release changed.

## Installation fix

On this PC all four existing Desktop shortcuts referenced the November 30 Viewer `cfbb96a`. Live and Stop additionally invoked `d7a4448` launcher scripts; their icons still came from a third extraction. SIM and Studio had their own separate launch location under Downloads. This was genuine routing drift; passing tests on the latest source could not correct those links.

Installed the verified payload to one stable, per-user `%LOCALAPPDATA%\Agentware\AgentDesk\Current` folder. Backed up all four original shortcuts, checked their previous identity, staged replacements, and read them back. All four now use the same installed scripts, Viewer, icons and working directory. The Live and Stop desk and Compose arguments, provider and model were preserved. No working desk was launched, stopped or switched to another provider. Existing owner data and the desktop's installed Python were not replaced.

Read-only regression check: run `tools/audit_local_desk_shortcuts.ps1 -Package PATH -ExpectedCommit FULL_SHA`. The repaired set passed; the backed-up original set was correctly rejected. Supply a separately obtained revision, not a version inferred from its folder name. This is a routing and manifest check, not proof a native desk can run.

## Observations, by evidence class

- **Installed entry:** Independently opened the actual installed GUI launcher scripts with their supported headless server flag. SIM served `prototype/index.html?sim=1` and Studio served `prototype/test-studio.html` over private loopback with HTTP 200. Both test processes shut down. Live and Stop script/argument resolution were verified without starting or signing anything on the live desk. This is not a GUI double-click or taskbar-ownership test.
- **Rendered Viewer:** Ran the actual exported HTML/JS/CSS and art with headless Edge on software rendering. In three sizes (1280x800, 850x650, 480x650), three finite demo samples per size went through intake printing, writing, completion and dispatch exactly once. Four audio-graph start/reset checks passed. Repeated the run with extra writing-phase captures at 240, 720 and 1200 ms. At first phase entry Pixel's hand is still reaching forward; at 720 ms the nib visibly touches the sheet, with the other hand supporting it. Both runs were accelerated; neither was a real 20-minute soak. The narrow Work panel displays "In progress" correctly but the old arrival caption "Demonstration delivery finished" can be mistaken for overall completion; treat this as wording about incoming delivery, not an actual completed job.
- **Fixture behavior:** 15 guided Codex live-source/Stop/receipt tests and 36 owner-control tests passed at the exact candidate source. Synthetic receipt tests verify linkage and reject stale, foreign or modified evidence; the owners' tests include signed controls. None claims fresh native model output.
- **Actual Codex setup:** Registered a separate, previously empty extraction as one exact native project and independently read it back with the installed Windows Codex CLI. Verified existing ChatGPT sign-in, available model choices, the four packaged Luna Medium selections and the new private Mailpit HTTP/SMTP listeners. Guided setup reached **ready to hand off**; it has not enrolled roles, signed Run, submitted a sample, or produced a receiving report. No user credentials were read and no metered Hermes job was submitted.

## Remaining gates

1. For the Codex test desk, the real owner selects the permission profile before enrollment. Recommended for this sample: workspace-only Worker and Director; Continuity and Intake are native read-only with scoped broker operations. Full filesystem access is not necessary to test this route.
2. Verify four distinct native session/model/permission readbacks. Only after separate signed Run authorization submit exactly one localhost synthetic shipment; verify a report plus one same-thread sandbox reply and signed Stop. Do not reseed on a lost acknowledgement.
3. A fresh supported Windows-account install, actual GUI focus/closure, real-time visual/audio soak and independent operator acceptance still have not been established for this build. Do not mark PS-01/03/04/05 complete on this evidence.

Private evidence and rollback copies are under `%LOCALAPPDATA%\Agentware\postcontest-acceptance-20261202`. Do not publish the test desk, its keys, mailbox contents or private shortcut metadata.
