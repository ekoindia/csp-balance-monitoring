"""
Nemotron-backed narration/prioritization models.

Everything here is either read-only narration (Insight, AnomalyFlag) or a
*draft* awaiting explicit human approval (DraftMessage) — PriorityCall's
reasoning is informational, not an instruction to act unattended. No model
in this app sends anything or writes to csp/api's own tables — autopilot
reads via csp.services like any other consumer and writes only its own
tables, the same "two front doors, one domain layer" boundary the API and
dashboard already keep (see docs/ARCHITECTURE.md).
"""

from __future__ import annotations

from csp.models import Csp, IngestLog
from django.db import models


class Insight(models.Model):
    """A Nemotron-generated narrative summary of network-wide numbers for
    one month — e.g. "12 CSPs dropped from S2 to NIL this week, concentrated
    in Bihar circle." Generated on a schedule
    (management/commands/generate_insights.py), never per page view."""

    month = models.CharField(max_length=7)  # "YYYY-MM", matches MonthlySummary.month
    headline = models.CharField(max_length=255)
    body = models.TextField()
    model_used = models.CharField(max_length=100)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self) -> str:
        return f"{self.month}: {self.headline}"


class PriorityCall(models.Model):
    """One CSP's rank + reason in a Nemotron-generated call-prioritization
    list for a month — reasons over gap + trend + account growth together,
    instead of the dashboard's plain smallest-gap sort. Informational only:
    ops decides who to actually call, this just orders the list."""

    month = models.CharField(max_length=7)
    csp = models.ForeignKey(Csp, on_delete=models.CASCADE, related_name="priority_calls")
    rank = models.PositiveSmallIntegerField()
    reason = models.CharField(max_length=500)
    signals_used = models.JSONField(default=dict, blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["csp", "month"], name="uniq_priority_call_csp_month")
        ]
        ordering = ["month", "rank"]

    def __str__(self) -> str:
        return f"{self.month} #{self.rank}: {self.csp_id}"


class AnomalyFlag(models.Model):
    """A Nemotron-reviewed ingestion run flagged as worth a human look —
    e.g. an implausible overnight account-count jump. Generated right after
    ingest_calling_sheet/ingest_transactions finish
    (management/commands/review_ingest_anomalies.py). Purely observational:
    never blocks, retries, or modifies the ingestion it reviews."""

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    ingest_log = models.ForeignKey(
        IngestLog, on_delete=models.CASCADE, related_name="anomaly_flags"
    )
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.LOW)
    description = models.TextField()
    raw_context = models.JSONField(default=dict, blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self) -> str:
        return f"{self.get_severity_display()}: {self.description[:60]}"


class ReviewedIngestRun(models.Model):
    """Marks that autopilot has already reviewed an ingestion run for
    anomalies — tracked separately from AnomalyFlag because "reviewed, no
    anomalies found" and "not yet reviewed" must be distinguishable, or
    review_ingest_anomalies would re-check (and re-bill Nemotron for) the
    same clean runs on every pass."""

    ingest_log = models.OneToOneField(
        IngestLog, on_delete=models.CASCADE, related_name="autopilot_review"
    )
    reviewed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"reviewed: ingest_log #{self.ingest_log_id}"


class AgentInteraction(models.Model):
    """One call to the language model, recorded exactly as it happened: the
    prompt, the context JSON that was injected, the raw reply, the token usage
    and whether it produced a usable answer. Rows are written once by
    `nemotron_client.chat_json` and never edited afterwards, so a past answer
    can always be explained from what the model was actually shown, not from
    live data that has since changed. What a person later did with the output
    (edit, approve, reject) lives on the produced record, e.g. DraftMessage."""

    class Outcome(models.TextChoices):
        OK = "ok", "Answered"
        UNAVAILABLE = "unavailable", "Unavailable"
        BAD_JSON = "bad_json", "Not valid JSON"

    purpose = models.CharField(max_length=60, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, default="")
    outcome = models.CharField(max_length=12, choices=Outcome.choices)
    system_prompt = models.TextField(blank=True, default="")
    # The user message: the real, already-computed figures the model was given.
    context = models.TextField(blank=True, default="")
    raw_output = models.TextField(blank=True, default="")
    error = models.CharField(max_length=300, blank=True, default="")
    prompt_tokens = models.PositiveIntegerField(null=True, blank=True)
    completion_tokens = models.PositiveIntegerField(null=True, blank=True)
    finish_reason = models.CharField(max_length=30, blank=True, default="")
    latency_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.purpose or 'call'} #{self.pk} ({self.outcome})"


class DraftMessage(models.Model):
    """A Nemotron-drafted nudge for one CSP (e.g. "you're only ₹125 away
    from S2") — DRAFT ONLY. This codebase has no messaging-provider
    integration, so nothing here is ever sent automatically: status starts
    at DRAFT, and only a human moving it to APPROVED in the admin (see
    admin.py's approve_drafts action) means "this is fine to send" — even
    then, actually sending it today is a manual copy-paste step, not
    something this code does on its own."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        SENT = "sent", "Sent"

    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"

    csp = models.ForeignKey(Csp, on_delete=models.CASCADE, related_name="draft_messages")
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.SMS)
    text = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    generated_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Feedback trail. `original_text` is what the model wrote and never changes;
    # `text` is what a person finally approved. `context` is the exact figures the
    # model was given for THIS CSP. Rows from before this trail existed have a
    # blank original_text and are left out of the edit metrics.
    interaction = models.ForeignKey(
        "AgentInteraction", on_delete=models.SET_NULL, null=True, blank=True, related_name="drafts"
    )
    # db_default as well as default: the previous release keeps inserting drafts without these
    # columns between `migrate` and the restart, and must not hit a NOT NULL error.
    original_text = models.TextField(blank=True, default="", db_default="")
    context = models.JSONField(default=dict, blank=True, db_default={})
    edit_distance = models.PositiveIntegerField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self) -> str:
        return f"{self.csp_id} ({self.get_channel_display()}, {self.status})"


class AgentTask(models.Model):
    """One coordinator-level investigation — the parent that ties together
    every specialist AgentRun/AgentFinding/AgentMessage spawned while
    working on it. `parent_task` is set when the coordinator replans after
    a rejected verification (see agent.py) — the child task IS the retry,
    not a fresh, disconnected investigation."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        NEEDS_DATA = "needs_data", "Needs data"
        FAILED = "failed", "Failed"

    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    parent_task = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="replans"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    final_status = models.CharField(max_length=255, blank=True, default="")
    # Snapshot of approved memory supplied to this investigation, including
    # text and provenance so an old run remains explainable after edits/expiry.
    memory_context = models.JSONField(default=list, blank=True)
    knowledge_context = models.JSONField(default=list, blank=True)
    context_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"AgentTask #{self.pk} ({self.status})"


class AgentRun(models.Model):
    """One execution of one agent (the coordinator, or a specialist:
    data_agent/balance_agent/transaction_agent/risk_agent/
    verification_agent/action_agent). `observation` holds facts returned by
    trusted tools (csp.services/csp.comparison via agent_tools.py) and, for
    the Action Agent, the separately labeled context snapshot it received;
    the snapshot's memory and reference excerpts are not verified facts.
    `reasoning_summary` is Nemotron's narrative
    *hypothesis* over those facts and must never be presented as a
    confirmed fact by any consumer of this record — see agent.py's module
    docstring for the trust boundary this enforces. `agent_name` is what
    Agent Monitoring's heatmap groups rows by — one real row per agent that
    has actually run, never an invented one."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        NEEDS_DATA = "needs_data", "Needs data"
        FAILED = "failed", "Failed"

    agent_name = models.CharField(max_length=100, default="csp_operations_agent")
    task_fk = models.ForeignKey(
        AgentTask, on_delete=models.CASCADE, null=True, blank=True, related_name="runs"
    )
    task = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    # Tool observations plus the Action Agent's labeled context snapshot.
    observation = models.JSONField(default=dict, blank=True)
    tools_used = models.JSONField(default=list, blank=True)
    # An AI-generated hypothesis/narrative, NOT a verified fact. Every
    # template rendering this must label it as such (see ai_operations.html).
    reasoning_summary = models.TextField(blank=True, default="")
    action_plan = models.TextField(blank=True, default="")
    final_status = models.CharField(max_length=255, blank=True, default="")
    error_message = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"AgentRun #{self.pk} ({self.agent_name}, {self.status})"


class AgentFinding(models.Model):
    """A structured, evidence-carrying claim one specialist hands off to
    another (or to the coordinator) — never free-form agent-to-agent chat.
    `evidence` is always real data returned by a canonical service (see
    `source`); `verification_status` starts PENDING and is only ever moved
    by the Verification Agent re-checking `evidence` against a fresh call
    to that same canonical service. An agent's own finding is NEVER treated
    as truth by another agent until verification_status == VERIFIED."""

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        NEEDS_REVIEW = "needs_review", "Needs review"
        INSUFFICIENT_DATA = "insufficient_data", "Insufficient data"
        CONFLICTING_DATA = "conflicting_data", "Conflicting data"
        STALE_DATA = "stale_data", "Stale data"

    task = models.ForeignKey(AgentTask, on_delete=models.CASCADE, related_name="findings")
    source_agent = models.CharField(max_length=100)
    target_agent = models.CharField(max_length=100, blank=True, default="")
    csp = models.ForeignKey(Csp, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    finding_type = models.CharField(max_length=100)
    evidence = models.JSONField(default=dict, blank=True)
    source = models.CharField(max_length=200)
    data_timestamp = models.DateTimeField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.finding_type} for {self.csp_id} ({self.verification_status})"


class AgentMessage(models.Model):
    """One structured handoff between agents (coordinator -> specialist, or
    specialist -> coordinator) — a JSON payload, never free-form chat. The
    complete, real routing trail behind the Agent Monitoring activity
    timeline and any "which agent talked to which" audit question."""

    task = models.ForeignKey(AgentTask, on_delete=models.CASCADE, related_name="messages")
    from_agent = models.CharField(max_length=100)
    to_agent = models.CharField(max_length=100)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.from_agent} -> {self.to_agent}"


class AgentVerification(models.Model):
    """The Verification Agent's independent check of one AgentFinding —
    kept as its own row (not just a field on AgentFinding) so a finding can
    be re-verified after a replan without losing the earlier verdict."""

    class Result(models.TextChoices):
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        NEEDS_REVIEW = "needs_review", "Needs review"

    finding = models.ForeignKey(
        AgentFinding, on_delete=models.CASCADE, related_name="verifications"
    )
    verifier_agent = models.CharField(max_length=100, default="verification_agent")
    result = models.CharField(max_length=20, choices=Result.choices)
    reasoning = models.TextField(blank=True, default="")
    verified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-verified_at"]

    def __str__(self) -> str:
        return f"{self.get_result_display()} for finding #{self.finding_id}"


class AgentAction(models.Model):
    """One thing the agent proposed/did during a run. A message_draft action
    always ties to a real DraftMessage row and inherits ITS status as the
    single source of truth (see agent_tools.verify_action) — this model
    never maintains an independent belief about whether a message was
    approved/sent that could drift from the real DraftMessage record."""

    class ActionType(models.TextChoices):
        MESSAGE_DRAFT = "message_draft", "Message draft"
        FOLLOWUP_TASK = "followup_task", "Follow-up task"
        ESCALATION = "escalation", "Escalation recommendation"
        REVIEW_FLAG = "review_flag", "Marked for review"
        INVESTIGATION = "investigation", "Investigation task"

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        PENDING_APPROVAL = "pending_approval", "Pending approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        EXECUTED = "executed", "Executed"
        FAILED = "failed", "Failed"
        NEEDS_REVIEW = "needs_review", "Needs review"

    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="actions")
    finding = models.ForeignKey(
        "AgentFinding", on_delete=models.SET_NULL, null=True, blank=True, related_name="actions"
    )
    csp = models.ForeignKey(Csp, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    action_type = models.CharField(max_length=20, choices=ActionType.choices)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROPOSED)
    draft_message = models.ForeignKey(
        DraftMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_result = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_action_type_display()} for {self.csp_id} ({self.status})"


class AgentToolCall(models.Model):
    """One tool invocation during a run — the factual audit trail behind
    "which tools did it use" (per-run) and the Agent Monitoring page's tool
    usage table (aggregated). Never stores hidden chain-of-thought, only
    which trusted tool was called, whether it succeeded, and a short
    factual summary of what it returned."""

    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="tool_calls")
    tool_name = models.CharField(max_length=100)
    called_at = models.DateTimeField(auto_now_add=True)
    success = models.BooleanField(default=True)
    summary = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["called_at"]

    def __str__(self) -> str:
        return f"{self.tool_name} ({'ok' if self.success else 'failed'})"


class AgentGuardrailEvent(models.Model):
    """Auditable allow/block decision made before a generated draft is saved."""

    class Decision(models.TextChoices):
        ALLOWED = "allowed", "Allowed to draft"
        BLOCKED = "blocked", "Blocked"

    run = models.ForeignKey(
        AgentRun,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="guardrail_events",
    )
    interaction = models.ForeignKey(
        AgentInteraction, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    source = models.CharField(max_length=30, default="action_agent")
    candidate_index = models.PositiveSmallIntegerField(default=0)
    csp_code = models.CharField(max_length=32, blank=True, default="")
    decision = models.CharField(max_length=8, choices=Decision.choices)
    reasons = models.JSONField(default=list, blank=True)
    checks = models.JSONField(default=list, blank=True)
    content_sha256 = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        audit_ref = f"run #{self.run_id}" if self.run_id else f"{self.source} interaction"
        return f"{self.get_decision_display()} candidate {self.candidate_index} in {audit_ref}"


class AgentMemory(models.Model):
    """Human-curated, reusable context for CSP Operations investigations.

    Active entries are immutable; corrections are made by archiving an entry
    and creating a replacement. Only active, in-date entries are retrievable.
    This stores operational knowledge, not changing balance/transaction facts.
    """

    class Scope(models.TextChoices):
        NETWORK = "network", "Network-wide"
        CSP = "csp", "One CSP"

    class Kind(models.TextChoices):
        OPERATIONAL_NOTE = "operational_note", "Operational note"
        PREFERENCE = "preference", "Preference"
        LESSON = "lesson", "Lesson learned"
        CONSTRAINT = "constraint", "Constraint"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    scope = models.CharField(max_length=12, choices=Scope.choices)
    csp = models.ForeignKey(
        Csp, null=True, blank=True, on_delete=models.CASCADE, related_name="agent_memories"
    )
    kind = models.CharField(max_length=24, choices=Kind.choices)
    title = models.CharField(max_length=200)
    content = models.TextField(max_length=3000)
    source = models.CharField(max_length=200, help_text="Where this knowledge came from.")
    source_ref = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    archived_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "scope"], name="agentmemory_status_scope_idx")]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.scope == self.Scope.CSP and not self.csp_id:
            raise ValidationError({"csp": "CSP-scoped memory must name a CSP."})
        if self.scope == self.Scope.NETWORK and self.csp_id:
            raise ValidationError({"csp": "Network-wide memory cannot name a CSP."})
        if self.status == self.Status.ACTIVE and (not self.approved_by_id or not self.approved_at):
            raise ValidationError("A memory entry must be approved before activation.")

    def save(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        if self.pk:
            old = type(self).objects.filter(pk=self.pk).first()
            if old and old.status == self.Status.ACTIVE:
                protected = (
                    "scope",
                    "csp_id",
                    "kind",
                    "title",
                    "content",
                    "source",
                    "source_ref",
                    "expires_at",
                )
                if any(getattr(old, field) != getattr(self, field) for field in protected):
                    raise ValidationError(
                        "Active memory is immutable; archive it and create a replacement."
                    )
                if self.status not in (self.Status.ACTIVE, self.Status.ARCHIVED):
                    raise ValidationError("Active memory can only remain active or be archived.")
            if old and old.status == self.Status.ARCHIVED:
                if self.status != self.Status.ARCHIVED:
                    raise ValidationError(
                        "Archived memory cannot be reactivated; create a replacement."
                    )
                protected = (
                    "scope",
                    "csp_id",
                    "kind",
                    "title",
                    "content",
                    "source",
                    "source_ref",
                    "expires_at",
                )
                if any(getattr(old, field) != getattr(self, field) for field in protected):
                    raise ValidationError("Archived memory is immutable.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.title} ({self.get_status_display()})"


class KnowledgeDocument(models.Model):
    """Versioned, source-backed reference document for agent retrieval."""

    class Category(models.TextChoices):
        SBI_RULE = "sbi_rule", "SBI rules"
        POLICY = "policy", "Policy"
        OPERATIONS = "operations", "Operations process"
        PRODUCT = "product", "Product reference"
        TECHNICAL = "technical", "Technical reference"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Approved"
        ARCHIVED = "archived", "Archived"

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category.choices)
    source = models.CharField(max_length=200)
    source_reference = models.CharField(max_length=500, blank=True, default="")
    version_label = models.CharField(max_length=80, blank=True, default="1")
    original_filename = models.CharField(max_length=255, blank=True, default="")
    file_type = models.CharField(max_length=10, default="text")
    content_hash = models.CharField(max_length=64, db_index=True)
    content_text = models.TextField(blank=True, default="")
    effective_from = models.DateField(null=True, blank=True)
    effective_until = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    archived_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "category"], name="knowledge_status_category_idx")
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if (
            self.effective_from
            and self.effective_until
            and self.effective_until < self.effective_from
        ):
            raise ValidationError(
                {"effective_until": "End date must be on or after the start date."}
            )
        if self.status == self.Status.ACTIVE:
            if not self.approved_by_id or not self.approved_at:
                raise ValidationError("A reference document must be approved before activation.")
            if not self.content_text.strip():
                raise ValidationError({"content_text": "Approved documents need searchable text."})

    def save(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        immutable = (
            "title",
            "category",
            "source",
            "source_reference",
            "version_label",
            "original_filename",
            "file_type",
            "content_hash",
            "content_text",
            "effective_from",
            "effective_until",
        )
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).first()
            if old and old.status in (self.Status.ACTIVE, self.Status.ARCHIVED):
                if self.status != old.status and not (
                    old.status == self.Status.ACTIVE and self.status == self.Status.ARCHIVED
                ):
                    raise ValidationError("Approved or archived documents cannot be reactivated.")
                if any(getattr(old, field) != getattr(self, field) for field in immutable):
                    raise ValidationError(
                        "Approved or archived content is immutable; add a new version."
                    )
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def chunk_count(self) -> int:
        return self.chunks.count()

    def __str__(self) -> str:
        return f"{self.title} v{self.version_label} ({self.get_status_display()})"


class KnowledgeChunk(models.Model):
    """A citable, searchable excerpt extracted from a knowledge document."""

    document = models.ForeignKey(KnowledgeDocument, on_delete=models.CASCADE, related_name="chunks")
    sequence = models.PositiveIntegerField()
    heading = models.CharField(max_length=255, blank=True, default="")
    page_number = models.PositiveIntegerField(null=True, blank=True)
    content = models.TextField()

    class Meta:
        ordering = ["document_id", "sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "sequence"], name="uniq_knowledge_chunk_order"
            )
        ]
        indexes = [
            models.Index(fields=["document", "page_number"], name="knowledge_chunk_location_idx")
        ]

    def __str__(self) -> str:
        return f"{self.document_id} chunk {self.sequence}"


class KnowledgeEvalCase(models.Model):
    """A human-labeled retrieval query and the documents expected to answer it."""

    title = models.CharField(max_length=160)
    query = models.CharField(max_length=500)
    category = models.CharField(
        max_length=20, choices=KnowledgeDocument.Category.choices, blank=True, default=""
    )
    expected_documents = models.ManyToManyField(KnowledgeDocument, related_name="evaluation_cases")
    top_k = models.PositiveSmallIntegerField(default=5)
    active = models.BooleanField(default=True)
    notes = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title", "id"]

    def __str__(self) -> str:
        return self.title


class KnowledgeEvalRun(models.Model):
    """One repeatable evaluation pass over the currently active labeled cases."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RUNNING)
    started_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    case_count = models.PositiveIntegerField(default=0)
    passed_count = models.PositiveIntegerField(default=0)
    mean_precision = models.FloatField(null=True, blank=True)
    mean_recall = models.FloatField(null=True, blank=True)
    mean_f1 = models.FloatField(null=True, blank=True)
    error = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"Knowledge retrieval eval #{self.pk} ({self.get_status_display()})"


class KnowledgeEvalResult(models.Model):
    """Immutable query/label/result snapshot for one case in one eval run."""

    run = models.ForeignKey(KnowledgeEvalRun, on_delete=models.CASCADE, related_name="results")
    case = models.ForeignKey(
        KnowledgeEvalCase, on_delete=models.SET_NULL, null=True, blank=True, related_name="results"
    )
    case_title = models.CharField(max_length=160)
    query = models.CharField(max_length=500)
    expected_document_ids = models.JSONField(default=list)
    expected_sources = models.JSONField(default=list)
    retrieved_documents = models.JSONField(default=list)
    relevant_retrieved = models.PositiveIntegerField(default=0)
    precision = models.FloatField(null=True, blank=True)
    recall = models.FloatField(null=True, blank=True)
    f1 = models.FloatField(null=True, blank=True)
    passed = models.BooleanField(default=False)
    error = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["case_title", "id"]

    def __str__(self) -> str:
        return f"{self.case_title} ({'pass' if self.passed else 'needs review'})"


class AgentGovernanceRecord(models.Model):
    """Versioned, human-approved operating policy for one AI workflow."""

    class AiSystem(models.TextChoices):
        CSP_OPERATIONS = "csp_operations", "CSP Operations Agent"
        SCHEDULED_NUDGES = "scheduled_nudges", "Scheduled CSP nudges"
        DAILY_INSIGHTS = "daily_insights", "Daily AI insights"
        KNOWLEDGE_RETRIEVAL = "knowledge_retrieval", "Knowledge retrieval"

    class RiskTier(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft — awaiting review"
        APPROVED = "approved", "Approved"
        RETIRED = "retired", "Retired"

    name = models.CharField(max_length=200)
    version_label = models.CharField(max_length=40, default="1")
    ai_system = models.CharField(max_length=24, choices=AiSystem.choices)
    risk_tier = models.CharField(max_length=10, choices=RiskTier.choices)
    purpose = models.TextField(max_length=2000)
    owner_team = models.CharField(max_length=120)
    data_categories = models.TextField(help_text="One category per line.")
    excluded_data = models.TextField(blank=True, default="")
    permitted_tools = models.JSONField(default=list, blank=True)
    output_limits = models.TextField(max_length=2000)
    human_oversight = models.TextField(max_length=2000)
    review_due = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    retired_by = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    retired_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "version_label"], name="uniq_agent_governance_version"
            )
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if not isinstance(self.permitted_tools, list):
            raise ValidationError({"permitted_tools": "Choose a list of registered tools."})
        from .agent_tools import TOOL_REGISTRY

        unknown = sorted(set(self.permitted_tools) - set(TOOL_REGISTRY))
        if unknown:
            raise ValidationError({"permitted_tools": f"Unknown registered tool(s): {unknown}."})
        if self.status == self.Status.APPROVED and not (self.approved_by_id and self.approved_at):
            raise ValidationError("An approved governance record needs a named superuser approver.")
        if self.status == self.Status.RETIRED and not (self.retired_by_id and self.retired_at):
            raise ValidationError("A retired governance record needs a named superuser reviewer.")
        if self.status == self.Status.RETIRED and not self.approved_at:
            raise ValidationError("Only an approved governance record can be retired.")

    def save(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        if self.pk:
            old = type(self).objects.filter(pk=self.pk).first()
            if old and old.status != self.Status.DRAFT:
                protected = (
                    "name",
                    "version_label",
                    "ai_system",
                    "risk_tier",
                    "purpose",
                    "owner_team",
                    "data_categories",
                    "excluded_data",
                    "permitted_tools",
                    "output_limits",
                    "human_oversight",
                    "review_due",
                )
                if any(getattr(old, field) != getattr(self, field) for field in protected):
                    raise ValidationError(
                        "Approved governance is immutable; create a new version instead."
                    )
                allowed_statuses = (
                    (self.Status.APPROVED, self.Status.RETIRED)
                    if old.status == self.Status.APPROVED
                    else (self.Status.RETIRED,)
                )
                if self.status not in allowed_statuses:
                    raise ValidationError("Retired governance records cannot be reactivated.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} v{self.version_label} ({self.get_status_display()})"
