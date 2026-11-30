# Deliver the result: same-thread reply or desk output

## Purpose

Put the result where the order says. Email gets one same-thread reply to the original sender through the local sandbox SMTP when the order's WHERE THE RESULT GOES says "Email: a reply to ..."; when it says no reply (or is missing or unclear), the report stays in the output folder and nothing is sent. A desk drop gets the report in the desk's output folder and no reply.

## When to use

After the report is written and verified, for an order that [Match the shipment](MATCH_SHIPMENT.md) registered as `new` or `revision` and that is still the current submission for its shipment. Duplicates, stale items and superseded orders get no reply.

## Inputs and outputs

- **In:** the order number; the verified report recorded in the ledger, from which the script drafts the reply body itself; the original sender, exactly as registered from the model-free sender record `DESK/sender-records/N.json`, which the order must agree with (see [Match the shipment](MATCH_SHIPMENT.md)); the desk's own sandbox address (the mailbox the inbox reads). The script reads the Mailpit SMTP and HTTP addresses from `DESK/mail.json`, which setup writes.
- **Out:** for email, one message with `In-Reply-To` and `References` set to the original Message-ID, the drafted body at `output/replies/N-body.txt`, a copy at `output/replies/N.eml`, and the reply state in the ledger. For a desk drop, the report at its output path and nothing sent.

## Needs

A terminal with Python 3.12 or later, and the desk's Mailpit on loopback: SMTP for sending and HTTP for checking. The desk setup publishes both and writes their addresses to `DESK/mail.json`. The script is [reply.py](reply.py).

## Procedure

1. **Desk drop:** send nothing. Confirm the report is at the output path the order names, then close the task with that path as evidence.
2. **Email:** you do not write the body; the script drafts it from the verified report. It states only the outcome: the purchase order, the shipment, and per item the quantity on the slip, counted and ordered, each in the unit its source gives, marked "differs" or "units differ". Nothing else goes in: no accepting, declining, keeping or returning goods, no prices or charges, no causes, no commitment to recount, confirm, settle or follow up. An item code, ID or unit that does not look like a short code shows as "(... not shown)", never as the cell's text. A question for the supplier, such as a request to resend a file Intake could not open, goes in the review pile, not in the reply.
3. Send, once the report is verified (`reconcile.py --verify-report` records it in the ledger). The script re-verifies without `--columns`, so a report that needed `--columns` cannot be replied to: record a dependency for the Director.

   ```sh
   python -B DESK/operator/receiving/reply.py --root DESK send --order 000003 --to supplier@example.test.invalid
   ```

   Do not pass `--from-address`: the script sends From the desk's own mailbox and refuses any other address. Do not pass `--smtp-host` or `--smtp-port`, and never probe for ports: the script reads them from `DESK/mail.json`. If it reports no SMTP endpoint, record a dependency for the owner.

   `--dry-run` writes the drafted body and the copy without sending; read them there. The body is sent exactly as drafted, and a body file written by anyone else is overwritten. Before sending, the script records the reply as pending, together with its Message-ID, recipient, subject and body digest.
4. Read the result:
   - `sent`: record the reply copy `output/replies/N.eml` as evidence; the ledger keeps its Message-ID.
   - `already-sent`: it went out before. Do not send again.
   - Exit 3, `uncertain`: run `reply.py --root DESK check --order N` (it reads the Mailpit address from `DESK/mail.json`; do not pass `--mailpit`). `check` records the reply as sent only when a Mailpit message matches its Message-ID, recipient and subject.
     - If nothing matches, delivery is still uncertain, because not finding it proves nothing. **Never resend on your own.** Record a dependency in the task for the Director or the owner, and keep other work moving.
     - The same applies if Mailpit cannot be reached.
     - Only the owner can release the reply for a resend, by stating that it was not delivered. Then run `reply.py --root DESK settle --order N --not-sent --owner-confirmed --reference 'where the owner said so'` and send once. Do not use `--owner-confirmed` on your own judgment or on the Director's advice.

## Verify

`reply.py check` reports `"found": 1` and state `sent` for the order. The copy at `output/replies/N.eml` shows the original sender in `To` and the original Message-ID in `In-Reply-To`. For a desk drop, the report exists at its destination and the ledger shows no reply.

## If something fails

The script refuses:

- a recipient other than the original sender;
- any address outside the reserved test domains and the special-use `.local` domain of the desk's own Mailpit mailbox;
- a non-loopback SMTP host;
- a Mailpit address that is not `http://` on a numeric loopback address with a port (it follows no redirect);
- a desk drop;
- an email whose order does not say the result goes by reply;
- a duplicate, stale or superseded order;
- an order with no recorded report, or one that no longer verifies (verify it again first);
- an email whose sender record is missing or disagrees with the order;
- a second send, or a resend of an uncertain reply without the owner's release.

A refusal is the intended limit. Do not get round it with another tool, the shell or a browser. If the order's reply destination looks wrong, for example because the order names a different Reply-To, that is Intake's to leave out: put a note in the review pile and ask the Director. Report a script defect to the Builder.
