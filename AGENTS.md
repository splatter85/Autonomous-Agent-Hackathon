## Agent Desk delivery rule

**Owner direction (2026-12-03): Agent Desk post-contest delivery.** Leave `main`, the `agent-desk-2026` tag, the contest submission and all contest release assets untouched. Use topic branches for work, and integrate reviewed changes into `post-submission/guided-installer`, the post-contest handoff branch. The integration owner can push that branch to `origin` after checking the exact packaged entry points. Do not merge or push to `main`; do not publish a GitHub Release or deploy by implication. A worker branch, commit, or open PR alone is not delivery.

<!-- eutonos:delegation:start -->

## EUTONOS delegation

This repository enables instruction-based delegation through the agent host's
existing worker tools. The repository's native owners, boot protocol, write
coordination, tests, and publication rules remain authoritative. Delegation
does not install EUTONOS services or grant writes, Git publication, deployment,
external effects, credentials, or model upgrades.

For optional orientation, an available EUTONOS source checkout offers
`python tools/workflow.py orient --root ROOT`. In an adopted repository with
an intentionally selected installed runtime and this managed wrapper, use
`python tools/eutonos_project.py workflow orient --root ROOT` instead. Omit
`--request` for cold entry with a 32,768-byte output budget; `workflow describe orient`
describes compatible requests and packets. Inspect source pins,
coverage, privacy and selection gaps before dependent work. The reader may
update its cache and fetch explicitly configured Shared Work refs when due.
If the command/runtime is missing, unavailable or incompatible, continue via
applicable native instructions, selected onboarding and exact native owners;
do not require a packet or a setup loop. Upstream onboarding references below
are guidance, not assumed consumer paths. Packets/receipts do not prove reading,
understanding, permission, identity, setup or acceptance. Supplied caller
identity remains unverified; prior receipt pins are untrusted comparison input.
Returned source pins describe observed inputs and validated exact RAM reads, not
caller ownership or authority.

At pickup, when the managed wrapper exposes settings, run
`python tools/eutonos_project.py settings status` once and honor its effective
routing and task overrides. Otherwise use the policy here without requiring a
missing runtime: adaptive delegation is on and model/effort selection is Auto.
The primary balances expected correctness, total cost, handoff, review, and
latency; prefer a cheaper helper only when it is likely to return the same useful
quality. A user task or session choice overrides the default. Persist a durable
choice only when explicitly requested.

The primary may give one bounded, non-recursive helper a complete assignment.
Moving above the current primary model requires user approval unless already
selected. Continue independent work while approval is pending; if no answer is
given, keep that work on the current primary. Read-only helpers need no write
lease. Writing helpers use the repository's existing coordination for their own
exact scope, preserve unrelated work, run relevant checks, and return source
paths, findings, changes, unresolved risks, and actual closeout. If delegation
is disabled or unavailable, the primary continues normally without a setup loop.

Use the eutonos-work-management skill for planning, approved project work,
UI/UX adjustments and meaningful closeout. The installed wrapper provides the
same instructions at `python tools/eutonos_project.py workflow guide task`.
If unavailable, follow this project's instructions, design guide and native work
owners. Use `workflow help` for commands supported by the selected runtime.

`version status` shows optional project/module versions separately from the
installed EUTONOS runtime. Follow the project's own version convention at useful
milestones; do not bump versions on every tiny edit. Portable reference docs
are upstream guidance, not the consumer's selected work board or acceptance.
## EUTONOS rule references

Index: `eutonos.rule-reference-index.v1`.
Canonical documents and applicable repository instructions retain authority.
Upstream references are guidance, not consumer owners or installed capabilities.
Keep the readable AGENTS/selected onboarding route if optional orientation is unavailable.

- `eutonos.rule.entry` | Required | Every entry and task; already-loaded exact selections can satisfy reading. | native `AGENTS.md` and applicable harness instructions. Reason: Resolve applicable repository and harness constraints before work.
- `eutonos.rule.onboarding` | Required-if | First entry, a new harness, lost context or an applicable uncompleted first-run exercise; follow native onboarding adaptations. | upstream reference `docs/AGENT_ONBOARDING.md` :: Mandatory reading and applicable setup, pickup and first-run exercise (`eutonos.doc.agent-onboarding`). Reason: Locate the complete applicable entry route, including source-pinned RAM, NAV, current/completed work and real closeout exercises.
- `eutonos.rule.selected-work` | Required-if | Picking up, executing, resuming or reporting admitted work; use the native selection's campaign/module readings. | native `WORK.md` (`autonomous-agent-hackathon.doc.current-task`). Reason: Find the selected work and its source-pinned native scope, checkpoint and next action.
- `eutonos.rule.reading-tiers` | Required-if | Selecting, changing or resolving a task reading map or context gap. | upstream reference `docs/CAMPAIGN_CONTEXT.md` :: Required, conditional and optional reading (`eutonos.doc.campaign-context`). Reason: Interpret task-relative reading labels and resolve material applicability uncertainty without omitting constraints.
- `eutonos.rule.completion-integration` | Required-if | Implementing or finishing work, interpreting a narrower deliverable, or assessing completion. | upstream reference `docs/WORK_MODEL.md` :: Completion contract; canonical wording in src/eutonos/completion_policy.py (`eutonos.doc.work-model`). Reason: Resolve the requested finish line and coordinator target integration against the applicable managed AGENTS contract and CLAUDE import.
- `eutonos.rule.delivery` | Required-if | Saving, integrating, publishing or judging delivered state. | upstream reference `docs/WORK_MODEL.md` :: Save, integrate and publish at useful milestones (`eutonos.doc.work-model`). Reason: Distinguish native writing, Git publication, target integration and runtime effects under the selected delivery route.
- `eutonos.rule.recording-closeout` | Required-if | Substantive work, tracked work, meaningful checkpoints or a task's closeout assessment. | upstream reference `docs/WORK_MODEL.md` :: Record substantive work before execution; Lightweight closeout filing (`eutonos.doc.work-model`). Reason: Find the recording boundary and native lifecycle route for this task.
- `eutonos.rule.workflow-procedure` | Required-if | Using an unfamiliar workflow operation, resolving coverage or recovering a failed phase. | upstream reference `docs/DEPLOYMENT_STARTUP.md` :: Guided task CLI; Shared Current Work; delivery and attribution (`eutonos.doc.deployment-startup`). Reason: Resolve actual checkout/installed commands, native source selection and phase-specific recovery.
- `eutonos.rule.campaign-gates` | Required-if | Planning, implementing, reviewing or closing a campaign stage. | upstream reference `docs/CAMPAIGN_LIFECYCLE.md` :: Review checkpoints and stage-closeout briefing (`eutonos.doc.campaign-lifecycle`). Reason: Locate applicable review, dependency and integration gates alongside the selected campaign.
- `eutonos.rule.build-and-review-guidelines` | Required-if | Substantial coding/architecture; every user-visible UI/UX adjustment, including small cosmetic changes; related review/resume. | upstream reference `docs/guidelines/README.md` :: Task map and checkpoints (`eutonos.doc.agent-guidelines`). Reason: Select research-backed building and review criteria while preserving native product contracts and existing review gates.
- `eutonos.rule.verification` | Required-if | Changing source or claiming verified behavior/readiness. | upstream reference `docs/PROJECT_HEALTH.md` :: Campaign-first verification and relevant checks (`eutonos.doc.project-health`). Reason: Select the smallest required checks for changed source and its consumers.
- `eutonos.rule.experience-navigation` | Optional | Additional experience or navigation would help; applicable entry/task requirements remain required. | upstream reference `NAV/WORKFLOWS.md` :: Task-relevant RAM, NAV and procedure routes (`eutonos.doc.workflow-navigation`). Reason: Find useful optional experience and source routes beyond any required onboarding exercise or task-selected source.
- `eutonos.rule.agent-access` | Required-if | Designing/using agent access, composing context or making provenance claims. | upstream reference `modules/agent-interface/CONTRACT.md` :: Adaptive context, not compulsory packets; identity and contribution provenance (`eutonos.doc.module-agent-interface`). Reason: Resolve access and caller/source provenance boundaries without assuming packet or installed capability support.
- Precedence reference `eutonos.rule.completion-integration` with `eutonos.rule.entry`, `eutonos.rule.delivery`, `eutonos.rule.campaign-gates`: Read the scoped implementation/integration contract beside applicable AGENTS/CLAUDE instructions and separate publication/effect rules; surface conflicts to their canonical owners.
- Precedence reference `eutonos.rule.reading-tiers` with `eutonos.rule.entry`, `eutonos.rule.onboarding`, `eutonos.rule.selected-work`, `eutonos.rule.experience-navigation`: Resolve each task's reading need against applicable entry requirements and actual dependencies; the Optional experience row does not downgrade required exercises or selections.

<!-- eutonos:delegation:end -->


<!-- eutonos:completion:start sha256=a91d46404e31b60530b8889782fd5c619cd22a8393ff2e05ce11969e0e32e78a -->
## Completion contract

Requests to implement features or finish campaigns, stages, slices or implementation work include integration and merging into the established target unless explicitly scoped to exploration, research, testing, prototypes or another narrower deliverable. Implementation is finished when scoped changes pass required checks, are integrated into that target, and the target state is verified. Local edits, a commit, passing tests, worker handback or an open PR are intermediate; unmerged implementation remains unfinished. The coordinator owns final integration. Resolve the target from repository and campaign rules (a stage target may be a campaign branch, not main); ask only about material ambiguity. Preserve required reviews, branch protections, dependency ordering, concurrent work and explicit narrower instructions. Use the appropriate fast-forward, squash or merge strategy. If blocked, state the exact remaining step rather than claim completion. Merge does not authorize deployment, installation, restart or release, bypass permissions, or widen the task. Follow applicable global and repository instructions; surface conflicts rather than silently overriding them.
<!-- eutonos:completion:end -->

The owner approved the full Docs, delegation, dashboard, NAV and RAM setup together after reviewing the read-only plan. The native setup slice records the verification and permission state.

<!-- EUTONOS setup: begin -->
## EUTONOS setup status

Docs configuration is readable through `eutonos.read.json`. Native owners remain authoritative. Verify the installation before claiming readiness; interrupted apply may be incomplete. Setup preferences do not dispatch work or schedule reminders.

- Docs: ready
- NAV: ready
- RAM: ready

3 of 3 selected modules ready. Next module: none.

- [architecture](docs/ARCHITECTURE.md)
- [current task](WORK.md)
- [purpose](README.md)

```tokenslang-setup
{"docs":"ready","manifest":"eutonos.adoption.json","nav":"ready","next_module":null,"preferences":{"continuation":"paused","last_offer_at":null,"next_eligible_at":null,"reminders":"off","reoffer_used":false},"profile":"eutonos.tokenslang.setup.v1","ram":"ready","selected_modules":["docs","nav","ram"]}
```
<!-- EUTONOS setup: end -->

## ChatGPT through Remote Desktop Commander

Use the authorized device's native checkout and verify its Git branch, HEAD and dirty state. Keep one integration owner and use an isolated worktree when the contest Builder has concurrent work. The visualizer's campaign is [Agent Visualizer](docs/campaigns/AGENT-VISUALIZER/README.md); its continuation ledger is [CHECKPOINTS](visualizer/CHECKPOINTS.md). Read them before changing the component.

**Owner-directed host boundary (2026-11-29):** all Agent Visualizer development, integration and qualification is on Windows Splatter in the contest repository. For the isolated polish branch use C:\Users\splat\source\repos\autonomous-agent-hackathon-visualizer-polish-20261128 and the [Windows pickup](visualizer/prototype/work-notes/polish-d-handoff.md). The full historical audit archive is C:\Users\splat\agent-visualizer-visual-audits. Do not switch to the Mac or another device without explicit owner authorization; report an unavailable PC as a blocker. Preserve historical evidence provenance and concurrent Builder work. Do not merge main during isolated polish work.

On Splatter the existing development runtime was verified at `C:\Users\splat\.eutonos\runtime\Scripts\python.exe`. When the wrapper cannot find its launcher, set `EUTONOS_PYTHON` to that verified interpreter **in the current shell**, then run `python -X utf8 tools/eutonos_project.py workflow guide task` and the selected work precheck. Recheck the path on another machine. Missing launchers do not require a new install, hook, service or model session.

Use the native managed board/NAV/RAM commands. The wrapper supplies this checkout's root. Enroll an external host and actor for the actual worktree as documented; never borrow another session's identity. If ChatGPT exposes no native thread ID, the supported closeout option `--client "ChatGPT Desktop Commander"` supplies a per-closeout identity; do not invent a Codex/Hermes ID. Read back the native filing and exact RAM result and verify Git delivery separately.

Preserve the running Hermes environment, ETHOS role contracts, existing setup prompts and unrelated work. The visualizer observes only an explicitly identified, authorized source; demonstration and imported/exported cuts must not be relabeled live. Capture provenance and original timestamps without changing them.
