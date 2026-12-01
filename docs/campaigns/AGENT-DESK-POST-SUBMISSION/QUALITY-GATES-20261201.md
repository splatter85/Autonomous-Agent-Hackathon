# Agent Desk post-submission quality pass

Keep the contest tag and submitted archive unchanged. This work is on the post-submission branch. Studio and SIM are disconnected from the real harness. Do not treat a successful simulation, package audit, or Viewer response as proof of a native harness run.

## Issues followed from report to fix

| Area | What was wrong | Gate |
| --- | --- | --- |
| Work and source status | SIM could ask its hosting origin for real Work records. A disconnected Viewer presented a Live badge. | Prove SIM opens Work and Calendar with no native requests; prove unavailable status while still showing healthy Live artifact links. |
| Viewer startup | An optional copier photo could keep Studio from opening; failed character art could retry every frame; a missing equipment skin could leave an empty machine. | Remove those assets in a private fixture, keep the procedural hardware and the previous character visible, then manually retry the character. |
| Scene continuity | Mugs vanished while interrupted coffee actors were walking out; birthday props disappeared in a single frame. | Interrupt with synthetic work and confirm mugs leave with their actors and birthday props fade without delaying work. |
| Installed Viewers | SIM and Studio did not check for a mixed or incomplete export before opening. | Test both pinned pages, the package's exact archive and manifests, corrected shortcuts, and failure guidance with a changed or missing member. |
| Celebration poses | The humanoid blower stopped at the chest, and the Aureus hat arm obscured the face. | Check the nozzle at the mouth, eyes visible, and interrupt the gesture with work. |
| Standalone audio | A private profile forgot mute or volume on restart; duplicate same-mode windows could both play. | Save only the volume percentage outside the ephemeral profile. Use Windows mode ownership and keep Studio opt-in; verify an existing instance receives the focus request. |
| Setup trust | Launching a process was presented as proof of an open window; extracted archives could be deleted without a warning that shortcuts depend on them. | Distinguish launch request from window readiness; specify a stable extraction location. |

## Still separate from this pass

- Fresh Windows user/VM: repeat setup for Hermes-only, Codex-only, and both from the exact archive, using pre-existing harness sign-in, an isolated job, its actual output, then signed Stop.
- Native live window lifecycle: prove the actual app window appeared and was reused. Closing the Viewer must not stop the desk or modify owner controls. The repair preview remains read-only.
- Stop and relocation: do not start or switch to a similarly named checkout automatically. If the installed checkout has been deleted, use the existing owner STOP control and verify the original desk state before repairing the shortcut.
- A 20-minute human visual and audio review remains separate from clock-accelerated/browser fixture evidence.
