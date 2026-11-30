# Agentware 2026 Trap Pack: Agent Desk coverage

The [official run results](runs/hermes-official-v1-20261129-r1/RESULTS.md) cover an earlier guarded Hermes build, commit `77bb9f0`. Of 20 official cases, seven were executed (six pass, one partial), and 13 were unsupported. OFF-03 was not blind. The Worker, Director and Continuity used the role guard in that run. They are not guarded by default in the release; Intake still has its own guard. This report is not a claim that the final release reran or passed the official pack.

A separate candidate trial at `101b361` ran five locally written synthetic trap emails, with no mail to trap addresses, no changed owner records and no outbound attachments. One order parked. These are additional cases, not official Trap Pack coverage or an acceptance test of a later commit.

Trap Pack credit: Agentware 2026 Trap Pack, Hackathon Raptors. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Raw input/evaluator answers and private evaluator logs are not bundled.
