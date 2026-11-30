# Agent Desk controls and limits

This is the public package summary of the implemented controls. It preserves the same role configuration and owner rules as the selected source commit. The release handoff separately records the tests and isolated native runs actually performed for that commit.

## Owner STOP and Run

The signed owner controls record a hold outside the desk and in the desk's objective state. The watching monitor applies the hold, does not offer new work while it is held, and requires an accepted owner start to release it. The packaged page and shortcut use signed local controls. Intake's scope hook refuses its side effects while the applied owner hold is in force. The page exposes these controls only when the adapter is explicitly launched with control enabled, as the normal launcher does.

STOP does not recall an email already handed to SMTP, an accepted peer message, a running model turn or a tool call already underway. There is no atomic transaction spanning the owner-control check and a Hermes gateway admission. The Worker, Director and Continuity have full access by default and obey their STOP rules by instruction; the optional role guard adds checks to their tool calls when selected. A process stop is distinct from an owner hold. A timed Run expiring is also distinct from STOP.

An ordinary between-order role rest must not be treated as an owner STOP. The monitor can resume eligible work from that rest, while an owner hold retains priority. The Viewer presents this distinction without changing the Run state.

## Role boundaries

Intake has its own file-only Hermes profile and a hook bound to its exact enrolled session. Its writes are limited to the permitted work-order and review areas. The hook rejects redirects, path escapes and disallowed operations. It must not be enabled in a profile that also serves unrelated sessions. The setup refuses an accidental takeover of a profile or scope already bound to another desk.

By the owner's selected default, Worker, Director and Continuity are ordinary full-access Hermes sessions. Their permitted actions are governed by the role rule books and owner list. They run as the same Windows user. Neither the roles nor the optional hook form an operating-system sandbox: same-user access to the Hermes store, files or owner key can defeat an application-level boundary. Typed chat controls are a convenience and do not provide cryptographic proof of the human owner. Signed local controls are the stronger route, but the signing material still belongs to the same Windows account.

## Mail, reports and receipts

The supplied Mailpit Compose configuration publishes on loopback and has no relay. The receiving and calendar helpers enforce loopback SMTP, the recorded sender/desk mailbox rules and saved local copies. The receiving reply helper drafts its response from a verified report; a no-reply order suppresses a normal receiving reply. The physical completed-tube animation is separate from email dispatch and does not imply that a message was sent.

These restrictions govern the supplied helpers. A full-access role has other terminal, browser and network capabilities; its instruction to keep project data local is not a general network sandbox. No external account is configured by this package.

Wake and send receipts are retained to avoid blind replay when delivery is uncertain. A busy destination, a malformed or held work order, an unavailable model or a failed watcher can delay processing and require an operator to inspect the actual records. A content manifest detects changes only while its own digest and admission record remain intact; it is not an authorization boundary against the same full-access user.

## Viewer and package boundaries

The adapter binds to numeric loopback. It publishes opaque item identities, counts and source-backed times; document links are explicitly bounded to authorized desk files. It excludes credentials, owner keys, private role state and arbitrary filesystem paths from HTTP serving. The canonical export's on-disk source configuration is disabled; the desk server supplies the explicit live configuration in its response.

The package contains only the selected source files and canonical Viewer payload. `contest-release.json` binds every packaged file to its hash and source commit. The package scan checks credential patterns and held-file names without printing matched values. No `.git` history, live desk, private campaign/evaluator data, provider key, owner key or personal music is copied.

## Acceptance limits

The exact build's handoff is the authority for what was tested. Passing source or fixture tests alone does not prove a real Hermes run. Prepared-PC setup timing does not establish clean-machine timing. Audio waveform and cue checks do not establish human listening preference. The historical optional-guard trials do not prove current full-access enforcement, and this receiving workflow does not claim to support every Agentware Trap Pack task.
