"""Read curated, approved memory for a later investigation.

Memory is supporting context, never a replacement for live domain data or
verification. Draft, archived, and expired entries are deliberately excluded.
"""

from __future__ import annotations

import datetime as dt
import re

from django.db.models import Q
from django.utils import timezone

from .models import AgentMemory


def get_relevant_memories(
    *,
    csp_code: str | None = None,
    query: str = "",
    limit: int = 10,
    as_of: dt.datetime | None = None,
) -> list[dict]:
    """Return active network memories and, when requested, memories for one CSP.

    Query word overlap drives ranking; CSP-specific entries win ties. Results
    preserve provenance and expiry for historical-context labeling.
    """
    limit = max(0, min(int(limit), 50))
    if not limit:
        return []
    now = as_of or timezone.now()
    memory_qs = AgentMemory.objects.filter(status=AgentMemory.Status.ACTIVE).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )
    if csp_code:
        memory_qs = memory_qs.filter(scope=AgentMemory.Scope.NETWORK) | memory_qs.filter(
            scope=AgentMemory.Scope.CSP, csp_id=csp_code
        )
    else:
        memory_qs = memory_qs.filter(scope=AgentMemory.Scope.NETWORK)

    rows = list(memory_qs.select_related("csp").order_by("-created_at"))
    terms = {word for word in re.findall(r"[\w-]+", query.casefold()) if len(word) > 2}

    def rank(row: AgentMemory) -> tuple[int, int, int]:
        searchable = f"{row.title} {row.content} {row.kind} {row.source}".casefold()
        matches = sum(term in searchable for term in terms)
        scoped = int(row.scope == AgentMemory.Scope.CSP)
        return (matches, scoped, row.pk)

    rows.sort(key=rank, reverse=True)
    return [
        {
            "id": row.pk,
            "scope": row.scope,
            "csp_code": row.csp_id,
            "kind": row.kind,
            "title": row.title,
            "content": row.content,
            "source": row.source,
            "source_ref": row.source_ref,
            "approved_at": row.approved_at.isoformat() if row.approved_at else None,
            "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        }
        for row in rows[:limit]
    ]


def add_to_task_context(task, entries: list[dict]) -> None:
    """Persist the exact approved memory snapshots associated with a task."""
    current = list(task.memory_context or [])
    known = {entry.get("id") for entry in current}
    for entry in entries:
        memory_id = entry.get("id")
        if memory_id not in known:
            current.append(entry)
            known.add(memory_id)
    task.memory_context = current
    task.save(update_fields=["memory_context"])
