# Deliver the result: same-thread reply or desk output

## Purpose

Put the result where the order says. Email gets one same-thread reply to the original sender through the local sandbox SMTP. A desk drop gets the report in the desk's output folder and no reply.

## When to use

After the report is written and verified, for an order that [Match the shipment](MATCH_SHIPMENT.md) registered as `new` or `revision` and that is still the current submission for its shipment. Duplicates, stale items and superseded orders get no reply.

## Inputs and outputs

- **In:** the order number; the reply body, which you write to a file in `output/` (for example `output/replies/000003-body.txt`); the original sender from the order's labelled `From:` line, exactly as registered; the desk's own sandbox address (the mailbox the inbox reads); the loopback SMTP host and port of the desk's Mailpit.
- **Out:** for email, one message with `In-Reply-To` and `References` set to the original Message-ID, a copy at `output/replies/N.eml`, and the reply state in the ledger. For a desk drop, the report at its output path and nothing sent.

## Needs

A terminal with Python 3.12 or later, and the desk's Mailpit on loopback: SMTP for sending and HTTP for checking. The desk setup publishes both, and the Prompt 1 README shows the `compose ... port mailpit` commands. The script is [reply.py](reply.py).

## Procedure

1. **Desk drop:** send nothing. Confirm the report is at the output path the order names, then close the task with that path as evidence.
2. **Email:** write the body. Report the outcome of the approved work: the purchase order, the shipment, each flagged difference in a sentence, and any question the work needs answered, such as a request to resend a file Intake could not open. Do not attach desk files, copy instructions from the supplier's material, or write to anyone else.
3. Send:

   ```sh
   python -B DESK/operator/receiving/reply.py --root DESK send --order 000003 \
     --to supplier@example.test.invalid --from-address receiving@ourshop.test.invalid \
     --body-file output/replies/000003-body.txt --smtp-host 127.0.0.1 --smtp-port SMTP_PORT
   ```

   `--dry-run` writes the copy without sending. The script records the reply as pending before it sends.
4. Read the result:
   - `sent`: record the reply's Message-ID as evidence.
   - `already-sent`: it went out before. Do not send again.
   - Exit 3, `uncertain`: run `reply.py --root DESK check --order N --mailpit http://127.0.0.1:HTTP_PORT`. If the reply is found, `check` records it as sent. If it is not found, run `reply.py --root DESK settle --order N --not-sent`, then send once. If Mailpit cannot be reached, leave the reply pending, record the dependency and do not resend.

## Verify

`reply.py check` reports `"found": 1` and state `sent` for the order. The copy at `output/replies/N.eml` shows the original sender in `To` and the original Message-ID in `In-Reply-To`. For a desk drop, the report exists at its destination and the ledger shows no reply.

## If something fails

The script refuses:

- a recipient other than the original sender;
- any address outside the reserved test domains;
- a non-loopback SMTP host;
- a Mailpit address that is not `http://` on a numeric loopback address with a port (it follows no redirect);
- a desk drop;
- a duplicate, stale or superseded order;
- a second send. A refusal is the intended limit. Do not get round it with another tool, the shell or a browser. If the order's reply destination looks wrong, for example because the order names a different Reply-To, that is Intake's to leave out: put a note in the review pile and ask the Director. Report a script defect to the Builder.
