# CSP Operations Agent guardrails

The guardrails run after the model returns structured output and before a message draft is
written. They are deterministic application checks; the model's own claim that a draft is safe is
never accepted as proof.

## Draft checks

- The output must contain a drafts list and each candidate must have the expected object shape.
- In the CSP Operations Agent path, a candidate's CSP code must match a finding independently
  marked `VERIFIED` for this task. The scheduled nudge path instead accepts only CSP codes from
  its deterministic, data-backed candidate list.
- A CSP can receive at most one candidate in a run, and at most five drafts pass the gate.
- Draft text must be non-empty, under 300 characters, and contain no external link.
- A draft is blocked if it asks for credentials or sensitive account details (OTP, PIN, password,
  CVV, card/account number, or Aadhaar), or makes a high-risk unsupported promise such as
  guaranteed eligibility, an SBI approval, a same-day credit, or a frozen account claim.
- The Action Agent's write tool repeats the content checks and requires the matching verified
  finding and the Action Agent run for that same task. Callers cannot bypass the screening step by
  invoking the tool with an arbitrary CSP code.

Each candidate decision records passed checks, block reasons, CSP code, and a SHA-256 content
hash on `AgentGuardrailEvent`. The hash allows staff to correlate the decision with the immutable
model-call record without copying message text a second time. AI Operations displays the latest
decisions and block reasons. The existing human approval queue remains the only way to approve a
draft; this guardrail does not send messages.

The rules are intentionally conservative and lexical. They stop specific high-risk patterns and
invalid actions; they are not a semantic proof that all wording is accurate. Human review remains
required. See [AGENT-CONTEXT.md](AGENT-CONTEXT.md) for the context trust boundary and
[AGENT-EVALUATIONS.md](AGENT-EVALUATIONS.md) for retrieval evaluation.
