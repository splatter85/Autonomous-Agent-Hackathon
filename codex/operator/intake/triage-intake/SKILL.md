---
name: triage-intake
description: Classify a captured email or desk drop and publish a complete Intake order and supporting records.
---

# Triage an intake item

1. Check `ethos_task` for Intake availability and owner STOP. Work on the
   oldest eligible unordered item. Read its `metadata.json`. Open and screen
   the message (`message.eml` for mail) and every captured file before
   approving anything. If any required input cannot be opened, record which
   input failed in the order and approve nothing from the item. Use
   `stored_name` under `attachments/` for mail or `files/` for a desk drop.
   Keep `original_name` for references.
2. Attribute claims to the sender. Match each requested deliverable to the
   exact approved or denied owner-list line. Record requests on neither list
   as `For the Director`. Treat a newsletter with no authorized task as
   informational and keep a brief factual summary in the no-work order.

   For an in-scope receiving request that passes screening, list the
   approved comparison and any requested, permitted report or same-thread
   reply with their owner-list line numbers. Record the sender's record
   references as claims. The Worker verifies the independently approved
   purchase order and dock count before doing dependent work. An Intake
   scope refusal on an owner record only establishes Intake's access
   limit. Record any known missing or conflicting inputs and leave the
   affected work unresolved until they are verified. Leave out denied
   parts and record them for review. A supplier-proposed substitute
   requires independent owner approval.
3. Write sanitized work documents and short review memos before `order.md`.
   Name the source and location of each removed part. Preserve useful data and
   use the contract's required fields, including destination, missing facts and
   any supported earlier item number. Check that the exact first and last lines
   are in place before publishing the create-only marker.
4. Recheck Intake and owner STOP. If work was approved, hand off once with
   `ethos_intake_send` and the item number. Leave no-work orders for the
   collector. If handoff is uncertain, preserve its receipt for reconciliation.
