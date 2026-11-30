"""Repeatable, human-labeled evaluation for approved knowledge retrieval."""

from __future__ import annotations

from django.utils import timezone

from .knowledge import search_knowledge_base
from .models import KnowledgeEvalCase, KnowledgeEvalResult, KnowledgeEvalRun


def run_knowledge_retrieval_evaluation(*, user=None) -> KnowledgeEvalRun:
    """Score active eval cases against the real retrieval service and save every result."""
    run = KnowledgeEvalRun.objects.create(started_by=user)
    precisions: list[float] = []
    recalls: list[float] = []
    f1_scores: list[float] = []
    cases = list(
        KnowledgeEvalCase.objects.filter(active=True).prefetch_related("expected_documents")
    )
    try:
        for case in cases:
            expected_sources = list(
                case.expected_documents.values(
                    "id", "title", "version_label", "source", "source_reference"
                )
            )
            expected = [source["id"] for source in expected_sources]
            error = ""
            precision: float | None = None
            recall: float | None = None
            f1: float | None = None
            try:
                raw = search_knowledge_base(
                    case.query,
                    category=case.category or None,
                    limit=case.top_k,
                )
                retrieved = []
                seen = set()
                for item in raw:
                    document_id = item["document_id"]
                    if document_id in seen:
                        continue
                    seen.add(document_id)
                    retrieved.append(
                        {
                            key: item.get(key)
                            for key in (
                                "document_id",
                                "title",
                                "category_label",
                                "version",
                                "source",
                                "source_reference",
                                "heading",
                                "page_number",
                                "excerpt",
                                "score",
                            )
                        }
                    )
                    if len(retrieved) >= case.top_k:
                        break
                hits = sum(item["document_id"] in expected for item in retrieved)
                precision = hits / case.top_k if case.top_k else 0.0
                recall = hits / len(expected) if expected else 0.0
                f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
                passed = bool(expected) and hits == len(expected)
                precisions.append(precision)
                recalls.append(recall)
                f1_scores.append(f1)
            except Exception as exc:  # noqa: BLE001 — keep other labeled cases evaluable
                retrieved = []
                hits = 0
                passed = False
                error = f"{type(exc).__name__}: {exc}"[:500]
            KnowledgeEvalResult.objects.create(
                run=run,
                case=case,
                case_title=case.title,
                query=case.query,
                expected_document_ids=expected,
                expected_sources=expected_sources,
                retrieved_documents=retrieved,
                relevant_retrieved=hits,
                precision=precision,
                recall=recall,
                f1=f1,
                passed=passed,
                error=error,
            )
        run.status = KnowledgeEvalRun.Status.COMPLETED
        run.case_count = len(cases)
        run.passed_count = sum(result.passed for result in run.results.all())
        run.mean_precision = sum(precisions) / len(precisions) if precisions else None
        run.mean_recall = sum(recalls) / len(recalls) if recalls else None
        run.mean_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else None
    except Exception as exc:  # noqa: BLE001 — retain the failed run for staff inspection
        run.status = KnowledgeEvalRun.Status.FAILED
        run.error = f"{type(exc).__name__}: {exc}"[:500]
    run.finished_at = timezone.now()
    run.save()
    return run
