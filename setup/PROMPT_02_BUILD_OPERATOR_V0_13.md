# Prompt 2 - Build the minimal Operator suit (v0.13)

Recipe candidate, November 25, 2026. Use the working Prompt 1 installation and BUILD_ORDER_MINIMAL_V11.md. Cold reproduction of this version has not run. v0.12 (November 27, owner direction) added the section "What the Operator is, and why the Worker uses it". v0.13 (same day, owner direction) adds only the outside-assistant route order to item 4; everything else is v0.12 unchanged.

## Deliberate simplicity

This system is deliberately simple. The architecture and requirements reflect prior development and testing. Follow the specified design closely. Reproduce the intended working system and make ordinary implementation decisions within that design. Use existing native capabilities.

If a substantial problem prevents the stated behavior, report the evidence and propose the smallest correction. Changes or enhancements to the established ETHOS and Operator baselines require Rick's explicit consent; the current assignment already authorizes the changes it expressly names. Once the requested functionality works and its meaningful basic check passes, finish the stage. Keep optional improvements for later owner-authorized prompts.

## What the Operator is, and why the Worker uses it

ETHOS keeps the work going. The Operator makes the agent doing it better at it. A model in a chat works alone: it has only what it knows, and what it learns, builds and gets wrong is gone when the chat ends, so the next agent, or the same one after a restart, starts again from nothing. The Operator is a role the ETHOS Worker steps into, like putting on a suit: a role guide, a menu of skills, small notes of lessons, an independent second view from the Director and a procedure for research. Rick, the owner, described it as the step from a single-core CPU to a multi-core one: "Many processing units operating as one to enhance capabilities."

What the Worker gains: it starts a task from what is already in the skill menu and notes instead of rebuilding it; it gets ideas, pitfalls and evidence it would not have alone, the context Rick would otherwise have to supply; and it does less rework. What it gives back: when a lesson cost it time, it keeps a short source-labelled note, so the next agent does not pay for it again. Domain skills come from Prompt 3. Rick: "If models and agents are people... operator is civilization..." His goal for whoever holds the role: "Your goal is to move the project and work forward, as well as advance the space and make it better and easier to help the operator persist and grow."

Put this where the Worker will read it. Open the Operator role guide with the paragraph below, so orientation at each new or materially changed task begins with why before what. Use the paragraph as written. It explains the role and adds no ETHOS duty; the rule books stay unchanged.

> **What the Operator is and why you use it.** You are the ETHOS Worker wearing the Operator role: a suit of skills, notes and companions around you. On your own, what you learn is gone when this chat ends and every job starts from nothing. Here, read the skill menu and the notes before you start a task, so you begin from what is already there instead of rebuilding it. Ask the Director for ideas and pitfalls when a choice matters, and use the research procedure when you are unsure. When a lesson cost you time, keep a short source-labelled note so the next agent, or you after a restart, does not pay for it again. Rick: "Many processing units operating as one to enhance capabilities." You still decide and answer for the result.

## What to build

Operator is a role and small capability environment worn by the existing ETHOS Worker. It provides skill access, relevant context, independent ideas and better research. Worker chooses, acts and remains accountable.

ETHOS maintains the overall objective and current task, persistent peers, native communication, monitoring, escalation, continuation and catastrophe recovery. Keep ETHOS and Operator as separately understandable components on this same executing agent. Equip the Worker before operational assignments begin. Use a short task-boundary loader for the separate role and menu files, reusing an installed loader when present. Task intake and task-specific recovery can be ordinary skills when needed.

## Minimal machinery

1. **Orientation:** provide a concise discoverable role guide. At a new or materially changed task, read the actual ETHOS objective/task and the role/skill menu, select relevant capabilities and retrieve useful context. Keep a small source-labelled note of a meaningful lesson when it helps. Existing memory or plain files are sufficient.
2. **Skill access:** expose a short menu of skill names, purposes and locations through available native discovery/read tools. Read detailed procedures when applicable. Retain current native permissions. Add a tool only for a demonstrated unmet requirement within owner authorization. Domain skills belong to Prompt 3.
3. **Idea Buddy:** supply a reusable procedure for independent alternatives, assumptions, pitfalls and useful context. Use the existing Director and native peer route. Give factual context and the real question. Worker evaluates the advice and records a consequential acceptance or rejection. Advice is not an approval gate and trivial work needs no consultation.
4. **Iterative research:** supply a reusable procedure for meaningful uncertainty: initial inquiry, actual completed evidence, then at least two substantive evidence-led follow-ups. Validate consequential claims against original sources and distinguish evidence, inference and uncertainty. The Operator selects this skill when the task benefits from it. Use the actual available authorized route. If the owner names an assistant, use a genuine conversation with it or report its absence rather than simulate or silently substitute it. Otherwise, for outside help, try in this order: ChatGPT in a browser where the host's user is already signed in; then Gemini the same way; then ChatGPT or Gemini through a free route that needs no sign-in; then ordinary web search. If a route needs a sign-in it does not have, or meets a CAPTCHA or limit, move to the next route. On the owner's host that means Rick's own sign-ins; on a judge's host, the judge's. Never create an account, pay, sign in for someone, or get past a sign-in page, CAPTCHA or usage limit. In a browser, pause three to five seconds between actions, wait for the complete reply and stay in the same conversation. Give the assistant the problem, what was observed and what was tried. Read the whole reply and ask at least two follow-ups drawn from what it said, and more while they still improve the understanding; with web search, make the two follow-ups above. Send nothing the task does not authorize, and never secrets or private data. The Worker still decides.

A role guide, skill menu/context note and these two procedures are sufficient if they work. Retain separately readable sources and load detailed skills on demand. Build the capability suit described here; additional services, dispatchers, recovery engines, monitors and persistent roles are outside this stage.

## Functional check

On the existing Worker, complete one fresh synthetic task that benefits from source context, useful Director advice and evidence-led research. Observe that the Worker discovers and reads the applicable guidance, produces the required artifact, and explains consequential use or rejection of advice. The Worker checks its result and closes. The separate rehearsal evaluator independently checks the original inputs and actual output. Preserve session identities and model routes.

Correct concrete defects in this authorized P2 build. Missing external research is a stated route limitation, not grounds to build infrastructure or claim external integration. A successful task demonstrates use, not measured superiority over a bare agent.

## Finish

Leave the minimal suit working. Record source, output, actual routes, assistance, remaining untested capabilities and available elapsed-time/usage evidence. A pickup or context note should be useful and concise; there is no word-count acceptance target. Further changes to established P1/P2 require Rick's consent. Hand off to the separate skills and integrated-test stages within the current assignment. Do not reopen working ETHOS as part of adding capabilities.
