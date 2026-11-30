# Changelog

<!-- eutonos:work-history:start -->

## Work completions

Derived from closeout results; agents write each result once.

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-881e455dc2f07152bf46",
  "title": "Repair test desk responsiveness and live Viewer arrivals",
  "summary": "Locally integrated test-desk repairs on current Workshop design 8bfd518; tested runtime 30b4707. One real managed SMTP job, 000132, arrived once, animated in 2.452 seconds, closed with report/reply evidence, and left zero actionable backlog. No campaign stage changed.",
  "status": "completed",
  "date": "2026-11-30",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "test-desk-responsiveness-20261130",
    "why": "Reduce poll latency, restore source-backed live arrival cues and tray alignment, preserve current design, and keep managed feeding responsive without weakening STOP or Intake guards.",
    "checks": [
      "337 integrated Python tests PASS; 51 follow-up controls/feed tests PASS independently; 52 launcher tests PASS; 419 Node tests PASS; independent review APPROVED; both arrival routes in headed fixtures PASS; one real SMTP item 000132 source-to-screen and closed task/report/reply VERIFIED; actual observer teardown incomplete after successful item outcome."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-99a8af1233ff6b5d7a6f",
  "title": "ECH-6 — Cross-pollinate native capabilities",
  "summary": "Hermes closeout 8313238 (RAM closeout-355c4ebbbf4c2c1f1a43, raw SHA-256 2afc03d4ee71d5dceee8e1bff526f9007d43b2de4f59d3ef1537404ff03d04d4), runtime 4822b61; Codex local runtime 69de378, closeout 752146a (closeout-b9cb6a92d30277f3d0bf, SHA-256 8f865f31...c367); Codex master checkpoint 43f090efcfe955ee811359d1553b06703280a93c, closeout-0307354017a264b8642e rev 1, RAM record SHA-256 ba97ff518908e1a5a212b8c1ad3cc92df5713d52386fff9fc2635ee896e1c1a2.",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-6",
    "why": "ECH-6 joint completion requires two separately attributed, mutually verified local closeouts; both are now recorded.",
    "checks": [
      "No code or runtime changed in this step; suites 344/171 recorded at 4822b61 in the Hermes closeout."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-99797c11a53063bc3f4b",
  "title": "ECH-5 — Establish common behavioral specification",
  "summary": "Hermes closeout 41f983e plus successor 4e0794f (RAM closeout-990db0677e6aaf44287e); Codex closeout b57731d (closeout-f9b6fadacd5e4f83b393); frozen spec commit 4c848ce; Codex master checkpoint 37a76971278706cb2b96c7fc79b261dc82a979d5, closeout-dc2b0c6c94eeea84c359 rev 1, RAM record SHA-256 4cd8da4497a0a3b4c88a028b827bad668e47b3c8923ec660a22daa46e75af541.",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-5",
    "why": "ECH-5 joint completion requires two separately attributed, mutually verified local closeouts and a frozen spec; all are now recorded.",
    "checks": [
      "No code or runtime changed; test suites not run."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-9489b8797c077191cb59",
  "title": "ECH-4 — Exchange architectural discoveries",
  "summary": "Codex verified the Hermes closeout b24ea13 (RAM closeout-3544315834ac32d5f16a, sha256 3b0fcb7e6ecc17f06f98eac092892a4eb5c25b5f172f8cd4f0860592bcd25dea; Crosstalk CTP0-2d0fd24cd7a0). Claude verified the Codex closeout e0fbeaf (RAM closeout-4b54dcdfb0d05f3307a7, sha256 4bd760eda09e155299c1074b76dfbc27579532fafdd328de719023accac72945; CTP0-d4c8249b405d). Codex master completion 2c07597a9367c5abc8fb26724d1445a33adfd75c, paired RAM closeout-ed86a6223b2ce69aa9cc, sha256 2a292ba80af6421cbc68e9c351e7c2df64cb7f9a348b05d66a967256f7a12009 (CTP0-8914f5734c85).",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-4",
    "why": "ECH-4 joint completion requires two separately attributed, mutually verified local closeouts; both are now verified.",
    "checks": [
      "Codex independently verified the Hermes ECH-4 closeout (CTP0-2d0fd24cd7a0, as relayed by the coordinator).",
      "Claude verified the Codex ECH-4 closeout (CTP0-d4c8249b405d, as relayed by the coordinator).",
      "No code or runtime changed; test suites not run."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-93e85027f4968f5c61be",
  "title": "ECH-1 — Mirror campaigns and establish coordination",
  "summary": "Hermes ECH-1 closeout 46cb19fbea6593d4dba954cdfc14a05a5f0ef0dc (RAM closeout-5825e213c082464bb4e8, sha256 32d5b717778961b86037f95edceaabff530190675edc8e50e711084eb3023729) verified by Codex (letter CTP0-d656d5143cc6). Codex refs read back by Claude: Codex closeout d66a912 (RAM closeout-da31b28c2dcfe46d9697, sha256 ed6b8c9a...); Codex master completion b2baa7b103bc7850c859dc92fd44cce87b3dcd04 with joint RAM closeout-9f4cbeb50c6100a72c67 revision 1, path RAM/record-31c911fe2b2efbd190a4385302dfef54598d9e5c2f9a78245454922d00234702.json, sha256 36e7050a1a8bf0cab99b99e6602d69055acee83d4affc8415724b1ff2edbee19 (Codex repository).",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-1",
    "why": "ECH-1 joint completion requires two separately attributed, mutually verified local closeouts; both are now verified.",
    "checks": [
      "Claude read back the Codex joint RAM with git show and sha256sum (as reported by the coordinator).",
      "Codex independently verified the Hermes closeout and RAM (Codex letter CTP0-d656d5143cc6, as relayed by the coordinator).",
      "No code or runtime changed; test suites not run."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-5c05228c8bc0aa645293",
  "title": "ECH-3 — Repair serious defects",
  "summary": "Codex verified Hermes integration d29bbb7 and closeout 42f185d (RAM closeout-5471673013b49f20d894, sha256 4f0ab155b922c7c57ade59a811c867a5d9a14454cb4c67ff07df68d55e4a2eef; Codex evidence 97ceba5, 405c40b and ccb8712; Crosstalk CTP0-1979cbdf3dc9). Claude verified the Codex closeout (planning commit d1936f6, RAM closeout-57c8375f36fa00323b90, sha256 d29e4adf9d22f6beec3600b3e142ec9055c1fc7892da031d4e3d94031c9823be; handback CTP0-d4550664898c). Codex master completion 5956a9df80a176e7518baafb0d7c10b7bffa637d, paired RAM closeout-5e1a60f21ed9ee9ccf8e, sha256 e05bea33615a1b34c66734f645976d0083ac74a9f31e7809b9fcd751e198d564 (CTP0-35b0a2e9ab4e).",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-3",
    "why": "ECH-3 joint completion requires two separately attributed, mutually verified local closeouts; both are now verified.",
    "checks": [
      "Codex independently verified the Hermes ECH-3 integration and closeout (CTP0-1979cbdf3dc9, as relayed by the coordinator).",
      "Claude verified the Codex ECH-3 closeout (CTP0-d4550664898c, as relayed by the coordinator).",
      "No code or runtime changed; test suites not run."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-54582671bcc5658bddbd",
  "title": "ECH-2 — Refresh baselines and reproduce findings",
  "summary": "Codex independently verified Hermes evidence d5adea2 and closeout 292ac18 (RAM closeout-064adce8fb3ce56d1a4a, sha256 27b9e8b1df3572cf8c032c2c46d65902bb94ddb999841b1f7ac9cb7357e84d74; Crosstalk CTP0-1add75ed8656). Claude verified the Codex closeout 8749ec1769a44805ebeb64b8389d4ee23ad53172 (RAM closeout-e90ac1276555258a9498, sha256 c74f849783c59c8fb97f6d00cccdbf3c961316e65a588b22b9c037b2a050add6; handback CTP0-fa2bc682054a).",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-2",
    "why": "ECH-2 joint completion requires two separately attributed, mutually verified local closeouts; both are now verified.",
    "checks": [
      "Codex independently verified the Hermes ECH-2 evidence and closeout (CTP0-1add75ed8656, as relayed by the coordinator).",
      "Claude verified the Codex ECH-2 closeout (CTP0-fa2bc682054a, as relayed by the coordinator).",
      "No code or runtime changed; test suites not run."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-373add7fb65cbd33f550",
  "title": "ECH-7 — Cross-review and repair",
  "summary": "Hermes closeout b9e3b37 (RAM closeout-ffeda5629d19d6a9acff, raw SHA-256 0901eea2499f776727146a9c00d54cd215a56f3b5d835afb1efed9d3065e0082), runtime 0f4704a; Codex master b26ee54ae70ffe5acd6eca141d88d774b1eb3ee3 on codex/agentware-prompt-5 (Complete paired ECH-7 and activate ECH-8), paired RAM RAM/record-042813809dad018283ae5a2bf08884bef3b0a3fdfa1a123e347fd3cca84f06fc.json, SHA-256 e8e427b5bc082d252d48b114ef1e1b1c268cff21455bcbb7eefb34fa3791109d, closeout-143cd081822e289928cf; it links b9e3b37 and closeout-ffeda5629d19d6a9acff.",
  "status": "completed",
  "date": "2026-11-29",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "ethos-convergence-hardening-7",
    "why": "ECH-7 joint completion requires two separately attributed, mutually verified local closeouts; both are now recorded.",
    "checks": [
      "No code or runtime changed in this step; suites 403/193 recorded at 0f4704a in the Hermes closeout."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-ec12c9ebf1ec4a3be243",
  "title": "Eye tracking and environmental awareness",
  "summary": "Independent eye travel, aperture constraints, eye-first turns and target reacquisition are implemented across all supported robots and views; qualified source is integrated into main.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-awareness",
    "why": "Execute the authorized AV11-AV15 polish campaign from C9 while preserving factual source semantics and original art.",
    "checks": [
      "20 actual-rig view comparisons changed visible eyes with zero hand-grip displacement.",
      "64 actual Chrome cases passed; 18 Atlas ink/arrival frames retained zero grip drift.",
      "Native main and GitHub main verified at f54ec4bdbe6b333e499c030a173024849af596d9."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-e31fd2142f8939eca22e",
  "title": "Observation scaffold correctness review",
  "summary": "KEEP the source-scoped scaffold. Forty-two focused tests, 36 real-browser import cases and additional author enumeration passed. Actual producer qualification is deferred to AV11 because Rick and the coordinator confirm the runtime has not been built.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-av8",
    "why": "Keep completion, dispatch, delivery, review and unavailable live facts independent.",
    "checks": [
      "visualizer/prototype/work-notes/c7-native-review-c8.md: AV8 KEEP/DEFER disposition",
      "visualizer/prototype/work-notes/runtime-handoff-av11.md"
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-c78967113c2f9ca5ca39",
  "title": "Contest transfer and provenance",
  "summary": "160 candidate files match their native bytes; all 69 original media files are unchanged. Twenty-seven code/config and 78 media rows audited. Reused EUTONOS wrapper provenance and undetermined artwork eligibility remain explicitly disclosed.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-av6",
    "why": "Preserve original history, artwork and actual timestamps with bounded contest claims.",
    "checks": [
      "visualizer/provenance/code-and-config-8993426.csv",
      "visualizer/provenance/art-and-evidence-8993426.csv",
      "visualizer/prototype/work-notes/provenance-review-c9.md: independent final audit; audit utility independently reviewed"
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-baad824b14064c01d7ea",
  "title": "Final assembled implementation review",
  "summary": "PASS for the standalone slice. Actual normal and reduced dispatches, exact flat reset, endpoint alignment, clean work rows, four robots/two rooms and narrow/keyboard behavior are evidenced. Live-agent acceptance remains AV11/AV12.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-av9",
    "why": "Catch material visual, interaction and projection defects before repository delivery.",
    "checks": [
      "visualizer/prototype/work-notes/c7-native-review-c8.md: AV9 PASS with final source hashes",
      "visualizer/prototype/evidence/c8-native-paper-cycle.jpg",
      "visualizer/prototype/evidence/c8-native-transfer-history.jpg"
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-b3cb17c835df161edbb6",
  "title": "Visual and observation refinement",
  "summary": "42 tests passed. Final scene d14aeb3b3f96b0330ddae7abb7ad443eeff595380adfa4c4938cb96b58ce44de passed normal/reduced Chrome dispatch and exact identity handoff after independent correction.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-av7",
    "why": "Correct the observed work-history omission and improve the visible rolling action while retaining grip geometry and clean controls.",
    "checks": [
      "visualizer/prototype/work-notes/runtime-history-c8.md",
      "visualizer/prototype/work-notes/paper-roll-c9.md",
      "visualizer/prototype/evidence/paper-roll-c9.png"
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-56339ef57948c4b95e75",
  "title": "Repository and EUTONOS integration",
  "summary": "GitHub main e5176b7da53e844d768ba054a0680fa00936be02 and the clean owner checkout match. NAV resolves nine committed records and all 36 bindings, adoption verification passes, the actual owner Chrome cycle passed, and checkpoint RAM closeout-d53a91403b5f4029f760 landed with current_verified true. The parent campaign remains open; live qualification and owner acceptance are AV11/AV12.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-av10",
    "why": "Deliver the existing animated workstation without replacing concurrent contest setup or claiming an unbuilt runtime.",
    "checks": [
      "visualizer/prototype/work-notes/integration-closeout-c9.md",
      "visualizer/prototype/work-notes/nav-review-c9.md: nine routes, 36 bindings, native current source/maps and committed retrieval",
      "visualizer/prototype/work-notes/launch-c9.md: actual owner checkout cycle and loopback preview",
      "RAM/record-6106fc1a5ac2c97122280fd9ce6f9f4f6866645c962e744c6473dcc0cfef5dbd.json",
      "setup tree 48905561a40d6a077b6b398f2e336888ffbfb17c preserved; all eight preexisting work records unchanged"
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-351ad1cc80b6d2bf0d6e",
  "title": "Personality and working micro-behaviors",
  "summary": "Distinct seeded working glances, thinking, hums, safe lifted-nib pen adjustment and queued-intake reactions compose without creating factual agent events; qualified source is integrated into main.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-acting",
    "why": "Execute the authorized AV11-AV15 polish campaign from C9 while preserving factual source semantics and original art.",
    "checks": [
      "Eight awareness tests plus full 62-test suite passed.",
      "Independent 128-run sweep: 230400 samples, no cosmetic pen rotation during nib contact.",
      "Long-work and role-burst browser checks passed; imported observations remain settled and silent."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-2563b1ecdc7b44f02629",
  "title": "Set up EUTONOS for the contest repository",
  "summary": "Project registration, Docs, delegation, dashboard, native board, NAV and RAM are ready on the existing runtime.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agentware-contest-eutonos-adoption",
    "why": "Rick chose the existing dev-linked EUTONOS setup used for his other repositories.",
    "checks": [
      "Committed NAV refresh 37cf93a; setup verify passed and the guided add plan reported every step done.",
      "Terra independently confirmed fresh NAV and reviewed the dev-linked checklist scope.",
      "Native campaign stage order, RAM readback and the dashboard projection were verified.",
      "Installer-managed project entries remain blocked and were not applied. The fresh Hermes build and its compaction recovery have not run."
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-1976ea49399c0907dc88",
  "title": "Continuation adequacy and native review",
  "summary": "KEEP the baseline. 38 baseline tests, all eight appearances, keyboard/narrow work rows and 256 contact checks passed.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-av5",
    "why": "Continue existing implementation and artwork from verified evidence.",
    "checks": [
      "visualizer/prototype/work-notes/c7-native-review-c8.md: independent AV5 KEEP disposition and native screenshots"
    ]
  }
}
```

```tokenslang-change
{
  "profile": "eutonos.tokenslang.change.v1",
  "id": "work-01f50b89ec94770ef644",
  "title": "Physical animation and cinematic polish",
  "summary": "Twenty-two additional source-derived finger bands, seated Aureus waist/upper-thigh support, smooth return poses and restrained shadows/reflections are integrated; original artwork and calibration are unchanged.",
  "status": "completed",
  "date": "2026-11-27",
  "evidence_refs": [
    {
      "path": "docs/WORK_ITEMS.md"
    }
  ],
  "extensions": {
    "work_id": "agent-visualizer-cinematic",
    "why": "Execute the authorized AV11-AV15 polish campaign from C9 while preserving factual source semantics and original art.",
    "checks": [
      "Three cinematic tests and independent non-author render/image review passed.",
      "Final 64 cases maximum projected grip error 1.6078e-13 scene pixels.",
      "All 78 prior media files, complete setup tree and runtime interface match C9; below-desk Aureus anatomy remains outside source coverage."
    ]
  }
}
```

<!-- eutonos:work-history:end -->
