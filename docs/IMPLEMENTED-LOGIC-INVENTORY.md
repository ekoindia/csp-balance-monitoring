# Implemented logic inventory

This inventory describes the application logic present in the project source. “Canonical” means
the logic that owns the displayed reported balance. “Shadow” or “evaluation” logic is deliberately
kept separate and does not replace SBI-reported values.

## 1. Source ingestion and validation

- **Calling Sheet ingestion:** locates required columns by header, parses Indian-formatted amounts
  and counts, normalizes CSP codes and identity fields, and persists daily reported Avg Balance,
  account count, and ingestion audit details.
- **Transaction workbook validation:** checks permitted extensions, size, worksheet, and required
  columns; accepts only the configured transaction-type allow-list and expected source sheet.
- **Transaction parsing and upsert:** parses transaction date/time and decimal amount, maps the
  allowed type to category/direction, links rows to CSPs, and uses the transaction reference for
  idempotent re-imports.
- **Watched-folder ingestion:** polls configured folders and dispatches the applicable ingestion
  jobs; completed and failed files follow the configured processing/quarantine workflow.
- **PMJDY ingestion:** reads account-count observations and monthly PMJDY blocks, normalizes month
  labels, validates rows, and retains dated observations rather than overwriting history.
- **SBI statement ingestion:** detects supported text/tabular formats from file contents, parses
  dates and Decimal amounts, records file hashes/import runs, and avoids duplicate rows on re-import.
- **Validation and failure audit:** malformed files/rows, missing headers, unsupported formats,
  duplicate content, overlaps, and conflicts are recorded with import outcomes rather than silently
  being treated as valid data.

## 2. Canonical CSP balance and Rule #19

- `csp_dailybalance` is the system’s source of **reported SBI Avg Balance**. Bankflow estimates and
  model predictions are stored elsewhere.
- Month-to-date MAB, slab, eligibility, incentive rate, and gaps are computed from reported balance
  history and account count; dbt builds deterministic aggregate marts and Django syncs the results
  into the API/dashboard summary table.
- Eligibility requires at least **200 BSBD accounts**. Unknown or lower counts are not assumed to
  qualify; the displayed slab is NIL.
- The configured balance bands are: NIL up to ₹2,500; S1 ₹2,501–₹4,000; S2 ₹4,001–₹6,000;
  S3 ₹6,001–₹10,000; S4 above ₹10,000.
- Annual incentive rates by slab are 0%, 1.10%, 1.20%, 1.25%, and 1.30%, respectively. Configured
  annual caps are ₹25,000 for S1, ₹35,000 for S2, ₹40,000 for S3, and ₹50,000 for S4.
- “Gap to minimum” is the non-negative amount needed to reach ₹2,501. “Gap to next slab” is
  calculated against the next balance threshold, or is empty for the top slab.
- Month-end MAB projection holds the latest known daily balance for the remaining days of the
  month. It is an explicit simple projection, not a trained forecast.
- Projected annual incentive uses projected per-account MAB × account count × slab rate, capped at
  the slab limit. It remains unavailable if account count is unknown.
- Seven-day trend is labeled improving above +2%, declining below −2%, otherwise stable; missing
  trend input is stable rather than fabricated.

## 3. Activity and historical comparisons

- Transaction workbook rows are separated into ONUS activity and other configured categories;
  dbt builds daily activity and monthly summary marts from ingested facts.
- CSP and network views can compare balances, transaction count/amount, and slabs across yesterday,
  a same-date previous-month comparison, or caller-selected dates.
- Same-date comparison handles shorter months through an explicit fallback policy instead of
  silently choosing a date.
- Trend logic calculates rolling averages, growth/decline streaks, last movement dates, and trend
  reversals from stored history.
- Movement buckets and percentage/absolute changes are computed in one shared comparison layer,
  so API and dashboard use the same definitions.
- Missing observations are represented as **NO_DATA**, never as a decline.
- Daily MTD readiness compares the current month’s MTD position with the equivalent previous-month
  position.
- Daily CSP snapshots preserve that day’s MTD average, slab, eligibility, and gap values for
  historical review.
- Network summaries include slab counts/distribution, average MAB, balance trends, account growth,
  daily activity, and transaction-type mix.
- Top movers and explainable at-risk lists identify material growth/decline, slab downgrade, and
  CSPs near the minimum threshold; reasons are exposed rather than represented as an opaque score.

## 4. Bankflow statement and movement logic — shadow domain

- Statement reconciliation checks opening balance, every running balance, closing balance, footer,
  expected pool account, malformed rows, and consistency with already-imported data.
- A valid but header-mismatched statement is partial; broken continuity or conflicts are
  quarantined and excluded from estimates.
- File SHA-256 and transaction-row identity support deduplication and overlap detection.
- Customer names and account numbers are not persisted: stored descriptions are constructed from
  allowed parsed fields and a hash is retained for verification/deduplication.
- Statement channels and row types map into approved categories. Only confirmed customer deposit
  and withdrawal categories feed the default customer movement metric. Transfers, off-us activity,
  bank/product entries, and unclassified rows are not silently counted as deposits/withdrawals.
- Pool-account sign is converted into customer-balance movement: `deposits − withdrawals`; reversals
  flip the sign. Raw pool credits/debits remain separately reportable.
- KO code resolution distinguishes exact, provisional variant, ambiguous/truncated, unmatched, and
  missing codes. Only permitted, confirmed matches are attributed; no placeholder CSP is created.
- Per-CSP/day flow aggregates are rebuilt from resolved statement rows; unattributed movement is
  reported separately with code-resolution coverage by row count and amount.
- Statement-day completeness is proven through continuity with the next statement’s opening
  balance; partial days are excluded from final estimation/evaluation windows.
- Daily shadow estimate incorporates account growth and net customer movement using the registered
  movement method; estimate records are separate from reported SBI balances.
- Final estimates are protected from routine rewriting. Authorized corrections preserve the
  superseded row snapshot and correction reason for audit.
- Flow validation compares chronologically held-out observations with baselines and records event
  coverage, confidence intervals, MAE gains, direction, and verdict. Insufficient history does not
  publish accuracy claims.

## 5. Learning and model governance for estimates

- Final shadow estimates can be frozen with their baseline, account count, PMJDY snapshot, movement,
  coverage, method, and confidence context.
- A prediction is matched to the next observed SBI refresh for that CSP; the SBI effective date is
  not invented when only first-seen dates exist.
- Outcomes record signed error, direction, horizon, and the carry-forward baseline error.
- Statement gaps, unmatched codes, provisional data, unreliable account counts, and stale sources
  are quality labels kept separate from model error.
- Accuracy reporting includes MAE, RMSE, signed error, over/under counts, and eligible percentage
  error, with slices by horizon, CSP, account-count group, and method.
- Human feedback is opinion-only and has no numeric value that could be mistaken for SBI ground
  truth; status changes are audited.
- Candidate methods include carry-forward, account-count-only, flow-only, and movement plus account
  growth. Methods are compared on time-ordered refresh events, not randomly mixed rows.
- Promotion requires a live-supported candidate, no business-rule block, an eligible recent
  recommendation, a superuser, and a written reason. Rollback is recorded. Promotion is not
  automatic.
- Prediction/outcome/feedback/evaluation/model-event history is insert-only by model and, where
  configured, database triggers.

## 6. AI operations and agent logic

- Scheduled narrative functions generate a network briefing, ranked call priorities, ingestion
  anomaly flags, and CSP message drafts from canonical application data.
- Model output is shape-validated and CSP codes are checked against the candidates supplied before
  records are saved. Model failure or invalid output is recorded and does not alter source balances.
- The CSP Operations Agent coordinates specialist agents for data, balance, transaction, risk,
  verification, action, and performance tasks.
- Findings carry evidence and are independently checked against canonical services; stale,
  missing, conflicting, and verified states are represented explicitly.
- Agents access application capabilities through a registry that limits which agent may call which
  tool. Unknown tool names and permission violations are rejected and audited.
- Agent actions are proposals. Message-draft creation requires a persisted Action Agent run and a
  matching verified finding for the same CSP and task.
- Drafts require human review/approval; the project has no provider integration that sends them.
- Model interactions capture purpose, prompt/context, response, outcome, latency, token counts, and
  failure state for staff audit. Quality summaries measure call reliability, task completion,
  acceptance/edit rates, correction size, and token use.

## 7. Memory, knowledge, evaluations, and AI guardrails

- **Memory:** network-wide or CSP-scoped operational notes, preferences, lessons, and constraints;
  only approved, active, unexpired entries are retrieved. Active/archived content is immutable;
  corrections use archive-and-replace.
- **Knowledge base:** staff can add text, Markdown, PDF, or Word references. Bounded extraction
  produces searchable chunks with source/version/heading/page metadata; only approved, effective
  documents are retrieved. Retrieval is lexical, not vector search.
- **Context assembly:** task snapshots preserve selected memory, reference excerpts, verified
  findings, provenance, and trust boundaries. Memory/reference text is untrusted context and cannot
  override system rules or fresh evidence.
- **Knowledge evaluations:** human-labeled query/document cases run through the production retrieval
  service and retain expected/retrieved snapshots with precision@K, recall, F1, and per-case pass.
- **Draft guardrails:** check response shape, eligible/verified CSP, duplicate/maximum draft limits,
  non-empty text under 300 characters, links, credential requests, sensitive identifiers, and
  unsupported high-risk claims. Each allow/block decision is audited with reasons and a content
  hash.
- **Governance register:** versioned AI purpose, owner, risk tier, permitted data/tools, excluded
  data, output limits, human oversight, and review date. Superuser approval/retirement is recorded;
  governance text documents policy but does not itself modify runtime permissions.

## 8. API and dashboard logic

- API-key authentication is per consumer; stored keys are hashes and endpoints enforce scopes.
- API response helpers provide standard data/list envelopes, pagination, request IDs, and structured
  errors. The API exposes CSP summaries/history/incentives/projections/transactions/comparisons,
  reports, bankflow, learning feedback, and agent-quality metadata.
- Dashboard pages use session login; staff-only operations are checked server-side, not just hidden
  from navigation. Viewer accounts receive read-only pages where configured.
- Dashboard and API call shared domain services for calculations; they do not maintain separate
  versions of Rule #19 or comparison logic.
- Operational pages cover data readiness, ingestion/pipeline status, CSP balances and explanations,
  comparisons, trends, month-end outlook, bankflow review, AI operations, drafts, memory, knowledge,
  evaluations, tools, governance, and agent quality/activity.

## 9. Operations and resilience logic

- Liveness and readiness health endpoints distinguish process health from database/data readiness;
  metrics are exposed separately.
- Redis supports dashboard caching, API throttling, and the queued agent worker. Cache/queue use is
  separate from the canonical persisted business values.
- Worker roles separate ingestion and agent workloads; web processes are stateless behind the
  internal load balancer. PostgreSQL is private to the Compose network.
- Ingestion, statement evaluation, and agent runs retain audit states so interrupted or failed work
  can be inspected and retried according to the command’s idempotency rules.

## Important limits

- SBI-reported Calling Sheet balances remain authoritative; shadow estimates do not overwrite them.
- Bankflow estimate quality and learning accuracy depend on sufficient real, complete statement
  and SBI-refresh history. “Logic exists” does not mean it has passed a real-data accuracy gate.
- The project does not automatically train/promote a model, send customer messages, or use vector
  search for knowledge retrieval.
- This list is based on repository code and documentation. External host-proxy behavior, deployed
  schedules, and which database migrations have run must be checked in the target environment.
