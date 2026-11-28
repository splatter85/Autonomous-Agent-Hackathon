# C17 repair ownership and geometry contract

Scope: C17-R1 through C17-R3 only. Rick authorized implementation, focused visible Chrome verification, integration and publication on 2026-11-28. C18–C21 and actual ETHOS integration are outside this session. Existing C16 evidence remains historical qualification.

Base: `a0753737d151630675955aa3c2f5684eb1014b8f`. Worktree: `autonomous-agent-hackathon-visualizer-c17-20261128`, branch `work/agent-visualizer-c17-20261128`. The primary is the sole Git integration owner. Native workers are GPT-6.2 Astra with Ultra reasoning; the available service tier is Priority, not Ultrafast.

| Owner | Exclusive production files | Test and receipt scope |
| --- | --- | --- |
| C17-R1 | `scene.js`, `scene-calibration.json` | `qa/c17-r1-*`, `work-notes/c17-r1-receipt.md` |
| C17-R2 | `cast-rig.js`, `cinematic-rig.js`, `pixel-rig.js`, `motion.js`, `awareness.js`, `grips.js` if needed | `qa/c17-r2-*`, `work-notes/c17-r2-receipt.md` |
| C17-R3 | `app.js` | `qa/c17-r3-*`, `work-notes/c17-r3-receipt.md` |
| Primary | common focused Chrome probe, evidence index, consolidated checkpoint, native filing, Git | Integration checks and visible owner preview |

Paths above are relative to `visualizer/prototype/`. A worker proposes cross-scope changes to the owning worker; ownership does not silently overlap.

## Shared contract

- SVG world coordinates remain 1536 × 865. Preserve established room art, desk, route endpoints and attachment anchors unless a demonstrated defect requires a coordinated adjustment.
- Rig `left` and `right` refer to the viewer's sides. The robot's left arm is viewer right and retrieves the outbound capsule.
- Foreground arm geometry is above desk and tube shells. Upper arms for Aureus and Atlas are behind the torso. A held prop lies above its supporting palm and below the contacting fingers; released tube capsules pass behind the near outlet rim. Intentional below-desk reaches remain occluded by the desk.
- Stored carriers belong to a layer behind the desk and do not cast a visible desktop shadow while hidden. Retrieval must produce continuous visible movement into the working area.
- Intake sheets use the shared tray angle and clipping while supported by the tray. On pickup, the paper's selected left-edge contact stays at the measured grip without a transform jump.
- Review stack geometry follows the same sheet perspective as the released review sheet. The sign is below/in front of the stack and clear of arm paths.
- R1 owns `getPaperRollContact(t)` and paper bend/curl geometry; R3 follows that contact in the roll movement. Its final contact is the agreed rolled-paper pinch, and a dispatch animation explicitly reaches the fully rolled state before loading.
- R2 preserves the measured world grip contract used by choreography. R3 requests body/depth/hand poses through existing APIs; contact solve failures are surfaced rather than silently accepted.
- Local completion, review, dispatch and actual delivery remain separate facts. Choreography does not create new source assertions.

Each package runs focused unit checks, browser probes and actual rendered screenshots using installed Google Chrome on Splatter, in isolated visible windows with automated audio muted. Test the affected robots and both existing rooms. No full 64-case matrix or claim of human visual acceptance.
