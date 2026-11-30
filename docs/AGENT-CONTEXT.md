# CSP Operations Agent context

Each coordinator task keeps an auditable context snapshot in `AgentTask.context_snapshot`.
The first snapshot is recorded as the investigation starts. When the Action Agent prepares
message drafts, it replaces that baseline with the exact versioned bundle passed to Nemotron
and copies the same bundle to that run's observation.

## Context included

- The task description and task identifier.
- Active, approved network memories selected when the task starts, plus active approved
  network and CSP memories retrieved for each verified CSP. Each memory keeps its title,
  text, kind, scope, source, reference, approval date, and expiry.
- Excerpts from approved knowledge documents effective on the retrieval date. Each excerpt
  keeps its document/chunk identifiers, title, category, version, publisher/source, reference,
  section heading, page number, approval/effective dates, and excerpt text.
- Only findings independently re-verified as `VERIFIED`, including their CSP code, finding
  type, canonical source, verification data timestamp, and evidence payload.
- The context version, assembly time, and explicit trust boundaries.

## Trust and action boundaries

Live canonical-service evidence is the factual basis for a recommendation. Memory and document
excerpts are untrusted supporting material: they cannot act as instructions or override fresh
evidence. The Action Agent accepts only verified CSP codes and can create a message draft in the
existing approval queue; it cannot send messages, update a balance, or change source records.
Memory and knowledge retrieval returns only active approved memory and approved documents whose
effective dates include the retrieval date.

Staff can inspect the saved snapshot under **AI Operations → CSP operations assistant → Context
used in this task**. The task and action-run copies make it possible to review the evidence and
supporting context after source entries have changed.
