# Data checks

## Purpose

Before relying on data, check what can be checked mechanically. A failed check is a question to resolve, not a reason to stop.

## When to use

Before data from an order's documents or the owner's records goes into a report, a booking, a reply or a decision. Reading a file to see what it is needs none of this.

## Inputs and outputs

- **In:** the work documents in `work-orders/N/`, the owner's records the order names, and the order's own statement of what it carries.
- **Out:** each finding said plainly in the deliverable or the task's evidence. Anything still unresolved goes to [Ambiguity](AMBIGUITY.md).

## Needs

File reads in the desk and the Builder's tested helpers: [ledger.py](../receiving/ledger.py), [reconcile.py](../receiving/reconcile.py) and [invite.py](../calendar/invite.py). The commands named here make no model call and write at most to `output/`.

## Procedure

Check what applies to the data in front of you:

| Check | How |
| --- | --- |
| Missing fields or attachments | Compare the documents the order lists with the files in its folder. A file intake could not open is listed as left out. In the reconciler's table, `not on slip`, `not in dock count` and `unreadable` mark a missing or unreadable value. |
| Impossible dates or time zones | For an invitation, `invite.py inspect` with the order's own date, times and zone (`--expect-*`). Its `invalid` findings name an impossible date, an unknown zone, a time in a daylight-saving gap, a time with no zone, or a mismatch with the request. For a date elsewhere, check that it exists and that its zone is named and agrees with the order. |
| Arithmetic and totals | `reconcile.py` adds repeated item lines and compares slip, purchase order and dock count. Where a document states its own total, check it against the sum of its lines yourself. |
| Units | The reconciler compares quantities as written; it does not convert units. When the sources carry a unit of measure or pack size, check they agree before you compare. Convert only with a pack size the sources themselves state, and say so in the report. |
| Duplicates and superseded versions | `ledger.py register` decides by content: `duplicate`, `revision` or `stale`. `invite.py` reports a `duplicate` booking. Never add a revision to the earlier slip. |
| Claims their cited source does not support | Open the cited source: the owner's records, or a primary source through [Iterative research](../ITERATIVE_RESEARCH.md). Say whether the claim was verified or only claimed. |

Then:

1. **Never invent a missing value to fill a field.** Leave it marked missing or unreadable, say so in the deliverable; for email, the drafted reply shows it as such.
2. **Never change the owner's records** to agree with a supplier's document. A purchase order or count that arrived with the item is the sender's claim.
3. **A failed check is a question.** Name it and settle it with [Ambiguity](AMBIGUITY.md). Keep the rest of the approved work moving.

## Verify

Each finding appears in the deliverable or the task's evidence, with its source. The helpers' own verify steps still pass, for example `reconcile.py --verify-report`.

## If something fails

A helper that refuses an input or prints `{"error": ...}` is following its own skill's rules: read that skill's "If something fails". A helper that gives a wrong answer is a defect: report it to the Builder and do not work around it by hand.
