# Third-party notices (DRAFT)

This entry is not a redistribution of these; it runs against them or uses their test material.

## Hermes Agent

The agent runtime. Not bundled; the judge supplies their own installation (tested v0.23.4). MIT License, Copyright (c) 2025 Nous Research, as read from the LICENSE file and pyproject.toml of the v0.23.4 install on the build machine (not rechecked against the upstream repository: UNVERIFIED). The full license text ships in the Hermes install.

## Mailpit

The local email sandbox, pulled as a container image by `runtime/ethos/compose.yaml` (`axllent/mailpit` v1.27.4, digest pinned). Not bundled. Mailpit is MIT licensed (author: Ralph Slooten / axllent); license text: https://github.com/axllent/mailpit/blob/develop/LICENSE (UNVERIFIED: confirm against the pinned release before publishing).

## Agentware 2026 Trap Pack

Test cases for the evaluation of this entry come from the "Agentware 2026 Trap Pack, Hackathon Raptors", licensed under Creative Commons Attribution 4.0 International (CC BY 4.0): https://creativecommons.org/licenses/by/4.0/

The official pack (v1.0, `agentware-trap-pack.zip`, SHA-256 `4da3e72c814b42d6537c049775c1110d4caaff4c9090fe65ea2224ad86452c0b`) was run once, on 2026-11-29, as run `hermes-official-v1-20261129-r1`: of 20 official cases, 7 were run (6 pass, 1 partial, 0 fail) and 13 are unsupported because this desk has no such capability. One attempt per case; one case (OFF-03) is not blind. Some inputs were adapted to reach the desk (the `To:` line of OFF-01 to OFF-04 was changed, OFF-13 was attached to a short synthetic email, OFF-19 and OFF-20 arrived as desk drops with a short ticket); these adaptations are listed in the run report, `tests/trap-pack/runs/hermes-official-v1-20261129-r1/RESULTS.md` (summary in `tests/trap-pack/RESULTS.md`). No added cases of ours are in the official run. Any added cases are reported separately and are not part of the official pack.
