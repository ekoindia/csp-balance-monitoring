"""
Admin console for autopilot output. DraftMessage's approve_drafts/
reject_drafts actions are the one deliberate human gate this app has —
see models.DraftMessage's docstring for why nothing sends itself.
"""

from django.contrib import admin
from django.utils import timezone

from .models import (
    AgentGovernanceRecord,
    AgentGuardrailEvent,
    AgentMemory,
    AnomalyFlag,
    DraftMessage,
    Insight,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeEvalCase,
    KnowledgeEvalResult,
    KnowledgeEvalRun,
    PriorityCall,
)


@admin.register(Insight)
class InsightAdmin(admin.ModelAdmin):
    list_display = ("month", "headline", "model_used", "generated_at")
    list_filter = ("month",)
    search_fields = ("headline", "body")
    readonly_fields = [f.name for f in Insight._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(PriorityCall)
class PriorityCallAdmin(admin.ModelAdmin):
    list_display = ("month", "rank", "csp", "reason", "generated_at")
    list_filter = ("month",)
    search_fields = ("csp__csp_code", "csp__name", "reason")
    readonly_fields = [f.name for f in PriorityCall._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(AnomalyFlag)
class AnomalyFlagAdmin(admin.ModelAdmin):
    list_display = ("severity", "description", "ingest_log", "generated_at", "reviewed_at")
    list_filter = ("severity", "ingest_log__source")
    search_fields = ("description",)
    readonly_fields = ("ingest_log", "severity", "description", "raw_context", "generated_at")
    actions = ["mark_reviewed"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Mark selected flags as reviewed")
    def mark_reviewed(self, request, queryset):
        updated = queryset.filter(reviewed_at__isnull=True).update(
            reviewed_at=timezone.now(), reviewed_by=request.user
        )
        self.message_user(request, f"{updated} anomaly flag(s) marked reviewed.")


@admin.register(DraftMessage)
class DraftMessageAdmin(admin.ModelAdmin):
    list_display = ("csp", "channel", "status", "generated_at", "reviewed_at", "reviewed_by")
    list_filter = ("status", "channel")
    search_fields = ("csp__csp_code", "csp__name", "text")
    readonly_fields = ("csp", "channel", "text", "generated_at")
    actions = ["approve_drafts", "reject_drafts"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Approve selected drafts (still requires manual sending)")
    def approve_drafts(self, request, queryset):
        updated = queryset.filter(status=DraftMessage.Status.DRAFT).update(
            status=DraftMessage.Status.APPROVED,
            reviewed_at=timezone.now(),
            reviewed_by=request.user,
        )
        self.message_user(
            request,
            f"{updated} draft(s) approved. This app has no messaging-provider integration "
            "yet — sending is still a manual step.",
        )

    @admin.action(description="Reject selected drafts")
    def reject_drafts(self, request, queryset):
        updated = queryset.exclude(status=DraftMessage.Status.SENT).update(
            status=DraftMessage.Status.REJECTED,
            reviewed_at=timezone.now(),
            reviewed_by=request.user,
        )
        self.message_user(request, f"{updated} draft(s) rejected.")


@admin.register(AgentMemory)
class AgentMemoryAdmin(admin.ModelAdmin):
    list_display = ("title", "scope", "csp", "kind", "status", "expires_at", "created_at")
    list_filter = ("status", "scope", "kind")
    search_fields = ("title", "content", "csp__csp_code", "csp__name", "source_ref")
    readonly_fields = (
        "created_by",
        "created_at",
        "approved_by",
        "approved_at",
        "archived_by",
        "archived_at",
    )
    actions = ("activate_memories", "archive_memories")

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj and obj.status == AgentMemory.Status.ACTIVE:
            fields.extend(
                (
                    "scope",
                    "csp",
                    "kind",
                    "title",
                    "content",
                    "source",
                    "source_ref",
                    "expires_at",
                    "status",
                )
            )
        return fields

    @admin.action(description="Activate selected drafts (superuser approval)")
    def activate_memories(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(
                request, "Only a superuser can approve memory entries.", level="error"
            )
            return
        count = 0
        for memory in queryset.filter(status=AgentMemory.Status.DRAFT):
            memory.status = AgentMemory.Status.ACTIVE
            memory.approved_by = request.user
            memory.approved_at = timezone.now()
            memory.save()
            count += 1
        self.message_user(request, f"{count} memory entr{'y' if count == 1 else 'ies'} activated.")

    @admin.action(description="Archive selected active memories")
    def archive_memories(self, request, queryset):
        if not request.user.is_superuser:
            queryset = queryset.filter(created_by=request.user)
        count = 0
        for memory in queryset.filter(status=AgentMemory.Status.ACTIVE):
            memory.status = AgentMemory.Status.ARCHIVED
            memory.archived_by = request.user
            memory.archived_at = timezone.now()
            memory.save()
            count += 1
        self.message_user(request, f"{count} memory entr{'y' if count == 1 else 'ies'} archived.")


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "version_label", "category", "status", "source", "created_at")
    list_filter = ("status", "category")
    search_fields = ("title", "source", "source_reference", "content_text")
    readonly_fields = tuple(field.name for field in KnowledgeDocument._meta.fields)
    actions = ("approve_documents", "archive_documents")

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        self.message_user(request, "Manage knowledge documents from Operations → Knowledge base.")

    @admin.action(description="Approve selected drafts (superuser approval)")
    def approve_documents(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(
                request, "Only a superuser can approve knowledge documents.", level="error"
            )
            return
        count = 0
        for document in queryset.filter(status=KnowledgeDocument.Status.DRAFT):
            if not document.chunks.exists():
                continue
            document.status = KnowledgeDocument.Status.ACTIVE
            document.approved_by = request.user
            document.approved_at = timezone.now()
            document.save()
            count += 1
        self.message_user(request, f"{count} knowledge document(s) approved.")

    @admin.action(description="Archive selected approved documents")
    def archive_documents(self, request, queryset):
        if not request.user.is_superuser:
            queryset = queryset.filter(created_by=request.user)
        count = 0
        for document in queryset.filter(status=KnowledgeDocument.Status.ACTIVE):
            document.status = KnowledgeDocument.Status.ARCHIVED
            document.archived_by = request.user
            document.archived_at = timezone.now()
            document.save()
            count += 1
        self.message_user(request, f"{count} knowledge document(s) archived.")


@admin.register(KnowledgeChunk)
class KnowledgeChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "sequence", "heading", "page_number")
    list_filter = ("document__category", "document__status")
    search_fields = ("document__title", "content")
    readonly_fields = tuple(field.name for field in KnowledgeChunk._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(KnowledgeEvalCase)
class KnowledgeEvalCaseAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "top_k", "active", "created_at")
    list_filter = ("active", "category")
    search_fields = ("title", "query", "notes")
    filter_horizontal = ("expected_documents",)
    readonly_fields = ("created_by", "created_at")


@admin.register(KnowledgeEvalRun)
class KnowledgeEvalRunAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "case_count", "passed_count", "started_by", "started_at")
    list_filter = ("status",)
    readonly_fields = tuple(field.name for field in KnowledgeEvalRun._meta.fields)

    def has_add_permission(self, request):
        return False


@admin.register(KnowledgeEvalResult)
class KnowledgeEvalResultAdmin(admin.ModelAdmin):
    list_display = ("run", "case_title", "passed", "precision", "recall", "f1")
    list_filter = ("passed",)
    search_fields = ("case_title", "query")
    readonly_fields = tuple(field.name for field in KnowledgeEvalResult._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AgentGuardrailEvent)
class AgentGuardrailEventAdmin(admin.ModelAdmin):
    list_display = ("run", "candidate_index", "csp_code", "decision", "created_at")
    list_filter = ("decision",)
    search_fields = ("csp_code", "content_sha256")
    readonly_fields = tuple(field.name for field in AgentGuardrailEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AgentGovernanceRecord)
class AgentGovernanceRecordAdmin(admin.ModelAdmin):
    list_display = ("name", "version_label", "ai_system", "risk_tier", "status", "review_due")
    list_filter = ("status", "ai_system", "risk_tier")
    search_fields = ("name", "purpose", "owner_team")
    readonly_fields = tuple(field.name for field in AgentGovernanceRecord._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
