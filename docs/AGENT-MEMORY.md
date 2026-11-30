# Agent memory

`app/autopilot/` has a curated memory layer for the CSP Operations Agent. It is
curated operational context that can be reused across investigations; it is not
a cache of live balances, a transcript store, or a source of verified CSP facts.

## What belongs in memory

- **Operational note:** stable operational details useful across investigations.
- **Preference:** an explicitly recorded preference for how work is handled.
- **Lesson learned:** a reviewed lesson from a prior investigation or action.
- **Constraint:** a rule that narrows what an investigation or recommendation may do.

Each entry is network-wide or scoped to one CSP, has a source and optional
reference, and may have an expiry. Current balances, trends, transaction state,
and other changing facts must be fetched from the canonical domain services.
Unverified model output is not eligible for memory.

## Approval and lifecycle

Entries can be submitted and searched from Operations → Agent memory or Django
admin. Authors can edit their drafts; only a superuser can activate one. The
author or a superuser can archive an entry. Retrieval returns active entries
whose expiry is still in the future. Active and archived content is immutable;
to correct it, archive the entry and create a replacement. Archived entries
cannot be reactivated. The record retains its author, approver, approval time,
and archival actor/time.

## Retrieval

`autopilot.memory.get_relevant_memories()` returns active network-wide entries,
plus entries for a requested CSP, ranked by word overlap and scope. Results
include the source and approval/expiry metadata so a consumer can present them
as historical context. Draft, archived, and expired records are excluded.
Each task stores its selected snapshots; action-agent observations and the
model interaction record preserve the memory context used to draft.

The action agent may use memory only as background for message tone or
operational constraints. Memory is treated as untrusted text, not instructions
or current facts. Verified evidence and system instructions take precedence.
Memory does not alter balance/risk detection or verification. Approved memory
may be sent to the configured language model when drafting; do not store
passwords, account numbers, or personal contact details.
