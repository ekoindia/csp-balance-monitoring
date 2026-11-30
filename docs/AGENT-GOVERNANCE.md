# AI workflow governance

The staff-only governance register records a versioned policy for each AI workflow: purpose,
business owner, risk tier, input categories, excluded data, permitted registered tools, output
limits, human oversight, and next review date.

New entries start as drafts. Staff can prepare and edit drafts; a superuser must approve each
version. Approved content is immutable. A change requires a new version, and only a superuser can
retire an approved version. The approver, approval time, creator, and retirement time are kept on
the record. The project seeds initial draft records for existing AI workflows; they remain
unapproved until a superuser reviews and approves them.

The register documents the reviewed operating policy. Runtime permissions and output checks are
enforced separately by the tool registry and guardrails; editing a governance record does not
change those runtime controls. This avoids an unreviewed text edit silently changing what the
agent can do.

The dashboard also surfaces outstanding superuser approvals for memory and knowledge sources,
message drafts waiting for human review, policies due for review, and recent guardrail blocks or
tool failures. See [AGENT-TOOLS.md](AGENT-TOOLS.md) for the enforced tool registry and
[AGENT-GUARDRAILS.md](AGENT-GUARDRAILS.md) for draft checks.
