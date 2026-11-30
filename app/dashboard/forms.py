from autopilot.agent_tools import TOOL_REGISTRY
from autopilot.knowledge import MAX_EXTRACTED_CHARS, MAX_UPLOAD_BYTES
from autopilot.models import (
    AgentGovernanceRecord,
    AgentMemory,
    KnowledgeDocument,
    KnowledgeEvalCase,
)
from csp.models import Csp
from django import forms
from django.db.models import Q
from django.utils import timezone


class AgentMemoryForm(forms.ModelForm):
    class Meta:
        model = AgentMemory
        fields = ("scope", "csp", "kind", "title", "content", "source", "source_ref", "expires_at")
        widgets = {
            "content": forms.Textarea(attrs={"rows": 5, "maxlength": 3000}),
            "expires_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }
        help_texts = {
            "content": (
                "Keep this to durable context. Current balances and activity are loaded live."
            ),
            "source": "Who or what provided this information?",
            "source_ref": "Optional ticket, task, or record reference.",
            "expires_at": "Optional. Expired entries are automatically excluded from retrieval.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["csp"].queryset = Csp.objects.order_by("name", "csp_code")
        self.fields["csp"].required = False
        self.fields["csp"].empty_label = "Choose a CSP (only for CSP-specific memory)"
        self.fields["scope"].help_text = "Network-wide memory is available to any investigation."


class KnowledgeDocumentForm(forms.ModelForm):
    file = forms.FileField(
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.docx,.md,.txt"}),
        help_text=(
            "PDF, Word, Markdown, or UTF-8 text; maximum 2 MB. Original files are not retained."
        ),
    )

    class Meta:
        model = KnowledgeDocument
        fields = (
            "title",
            "category",
            "source",
            "source_reference",
            "version_label",
            "effective_from",
            "effective_until",
            "content_text",
        )
        widgets = {
            "effective_from": forms.DateInput(attrs={"type": "date"}),
            "effective_until": forms.DateInput(attrs={"type": "date"}),
            "content_text": forms.Textarea(attrs={"rows": 8, "maxlength": MAX_EXTRACTED_CHARS}),
        }
        help_texts = {
            "source": "Name the authoritative document, team, or publisher.",
            "source_reference": "Optional URL, policy number, or reference location.",
            "version_label": "For example: 2026-01 or v2.1.",
            "effective_from": "Optional. Future documents are not retrieved before this date.",
            "effective_until": "Optional. Expired documents are excluded from retrieval.",
            "content_text": (
                "Paste searchable text instead of uploading a file; max 500,000 characters."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["content_text"].required = False
        self.fields["content_text"].max_length = MAX_EXTRACTED_CHARS

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if uploaded and uploaded.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError("Uploads are limited to 2 MB.")
        return uploaded

    def clean(self):
        cleaned = super().clean()
        upload = cleaned.get("file")
        pasted = cleaned.get("content_text")
        existing_text = self.instance.content_text if self.instance and self.instance.pk else ""
        if not upload and not (pasted or existing_text or "").strip():
            raise forms.ValidationError("Upload a document or paste its text.")
        return cleaned


class KnowledgeEvalCaseForm(forms.ModelForm):
    expected_documents = forms.ModelMultipleChoiceField(
        queryset=KnowledgeDocument.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        help_text="Choose the approved documents that should answer this query.",
    )

    class Meta:
        model = KnowledgeEvalCase
        fields = ("title", "query", "category", "expected_documents", "top_k", "notes")
        widgets = {
            "query": forms.TextInput(attrs={"maxlength": 500}),
            "top_k": forms.NumberInput(attrs={"min": 1, "max": 20}),
        }
        help_texts = {
            "top_k": "How many distinct documents to retrieve for scoring (1–20).",
            "notes": "Optional note about what this query is intended to check.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["expected_documents"].queryset = (
            KnowledgeDocument.objects.filter(status=KnowledgeDocument.Status.ACTIVE)
            .filter(Q(effective_from__isnull=True) | Q(effective_from__lte=today))
            .filter(Q(effective_until__isnull=True) | Q(effective_until__gte=today))
            .order_by("title", "version_label")
        )
        self.fields["category"].required = False

    def clean_top_k(self):
        value = self.cleaned_data["top_k"]
        if not 1 <= value <= 20:
            raise forms.ValidationError("Choose between 1 and 20 results.")
        return value


class AgentGovernanceForm(forms.ModelForm):
    permitted_tools = forms.MultipleChoiceField(
        choices=[(name, name.replace("_", " ").title()) for name in TOOL_REGISTRY],
        required=False,
        widget=forms.SelectMultiple(attrs={"size": 8}),
        help_text="Select only the registered tools this workflow is allowed to use.",
    )

    class Meta:
        model = AgentGovernanceRecord
        fields = (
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
        widgets = {
            "purpose": forms.Textarea(attrs={"rows": 3}),
            "data_categories": forms.Textarea(attrs={"rows": 3}),
            "excluded_data": forms.Textarea(attrs={"rows": 2}),
            "output_limits": forms.Textarea(attrs={"rows": 3}),
            "human_oversight": forms.Textarea(attrs={"rows": 3}),
            "review_due": forms.DateInput(attrs={"type": "date"}),
        }
        help_texts = {
            "review_due": "Set a date for the next documented review.",
            "excluded_data": (
                "List data the workflow must not use. Leave blank only if documented elsewhere."
            ),
        }
