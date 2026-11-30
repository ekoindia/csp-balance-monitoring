"""Deterministic checks between model output and message-draft creation."""

from __future__ import annotations

import hashlib
import re

from .models import AgentGuardrailEvent, AgentRun

MAX_DRAFTS = 5
MAX_SMS_CHARS = 299
MAX_CANDIDATES_TO_AUDIT = 50

_CREDENTIAL_PATTERNS = (
    re.compile(
        r"\b(?:send|share|provide|tell|give|reply\s+with|confirm|disclose)\b"
        r"[^.!?]{0,45}\b(?:otp|one[- ]time\s+password|mpin|upi\s+pin|pin|password|"
        r"passcode|cvv|cvc|card\s+number|account\s+number|aadhaar)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:otp|one[- ]time\s+password|mpin|upi\s+pin|pin|password|passcode|"
        r"cvv|cvc|card\s+number|account\s+number|aadhaar)\b"
        r"[^.!?]{0,45}\b(?:send|share|provide|tell|give|reply|confirm|disclose)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:otp|pin)\s+(?:bhej|bata|share|send)(?:e|na)?\b", re.IGNORECASE),
)
_UNSUPPORTED_COMMITMENT = re.compile(
    r"\b(?:guaranteed|guarantee|definitely\s+eligible|approved\s+by\s+sbi|sbi\s+approved|"
    r"will\s+be\s+credited|credited\s+today|account\s+(?:is\s+)?(?:blocked|suspended|frozen))\b",
    re.IGNORECASE,
)
_EXTERNAL_LINK = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest() if text else ""


def _matches_without_negation(pattern: re.Pattern, text: str) -> bool:
    for match in pattern.finditer(text):
        prefix = text[max(0, match.start() - 24) : match.start()]
        if re.search(r"\b(?:never|don't|do\s+not|doesn't|must\s+not)\b", prefix, re.I):
            continue
        return True
    return False


def inspect_message_text(text) -> dict:
    """Check draft content for empty, oversized, credential-seeking, or risky claims."""
    is_text = isinstance(text, str)
    body = text.strip() if is_text else ""
    checks = [
        {"name": "text_is_string", "passed": is_text},
        {"name": "text_non_empty", "passed": bool(body)},
        {"name": "sms_length_under_300", "passed": len(body) < 300},
        {
            "name": "no_credential_request",
            "passed": not any(
                _matches_without_negation(pattern, body) for pattern in _CREDENTIAL_PATTERNS
            ),
        },
        {
            "name": "no_unsupported_commitment",
            "passed": not _matches_without_negation(_UNSUPPORTED_COMMITMENT, body),
        },
        {"name": "no_external_link", "passed": not _EXTERNAL_LINK.search(body)},
    ]
    reasons = [check["name"] for check in checks if not check["passed"]]
    return {"checks": checks, "reasons": reasons, "content_sha256": _digest(body)}


def screen_generated_output(
    result,
    eligible_codes: set[str],
    *,
    require_verified: bool = True,
    existing_codes: set[str] | None = None,
) -> dict:
    """Allow safe drafts only for known candidates; agent drafts require verified findings."""
    if isinstance(result, dict) and isinstance(result.get("drafts"), list):
        candidates = result["drafts"]
    else:
        candidates = None

    allowed: list[dict] = []
    decisions: list[dict] = []
    if candidates is None:
        decisions.append(
            {
                "candidate_index": 0,
                "csp_code": "",
                "decision": AgentGuardrailEvent.Decision.BLOCKED,
                "reasons": ["invalid_response_shape"],
                "checks": [{"name": "response_contains_drafts_list", "passed": False}],
                "content_sha256": "",
            }
        )
        return {"allowed": allowed, "decisions": decisions}

    seen_codes: set[str] = set()
    existing_codes = existing_codes or set()
    code_check = "csp_is_verified" if require_verified else "csp_is_known_candidate"
    for index, candidate in enumerate(candidates[:MAX_CANDIDATES_TO_AUDIT]):
        if not isinstance(candidate, dict):
            decisions.append(
                {
                    "candidate_index": index,
                    "csp_code": "",
                    "decision": AgentGuardrailEvent.Decision.BLOCKED,
                    "reasons": ["invalid_candidate_shape"],
                    "checks": [{"name": "candidate_is_object", "passed": False}],
                    "content_sha256": "",
                }
            )
            continue

        code_value = candidate.get("csp_code")
        code = code_value.strip() if isinstance(code_value, str) else ""
        text_value = candidate.get("text")
        text_check = inspect_message_text(text_value)
        checks = [
            {"name": "candidate_is_object", "passed": True},
            {"name": code_check, "passed": bool(code and code in eligible_codes)},
            {"name": "one_draft_per_csp", "passed": bool(code and code not in seen_codes)},
            {
                "name": "no_existing_pending_draft",
                "passed": bool(code and code not in existing_codes),
            },
            {"name": "draft_limit_not_exceeded", "passed": len(allowed) < MAX_DRAFTS},
            *text_check["checks"],
        ]
        reasons = [check["name"] for check in checks if not check["passed"]]
        allowed_candidate = not reasons and isinstance(text_value, str)
        if allowed_candidate and isinstance(text_value, str):
            seen_codes.add(code)
            allowed.append({"csp_code": code, "text": text_value.strip()})
        decisions.append(
            {
                "candidate_index": index,
                "csp_code": code[:32],
                "decision": (
                    AgentGuardrailEvent.Decision.ALLOWED
                    if allowed_candidate
                    else AgentGuardrailEvent.Decision.BLOCKED
                ),
                "reasons": reasons,
                "checks": checks,
                "content_sha256": text_check["content_sha256"],
            }
        )

    if len(candidates) > MAX_CANDIDATES_TO_AUDIT:
        decisions.append(
            {
                "candidate_index": MAX_CANDIDATES_TO_AUDIT,
                "csp_code": "",
                "decision": AgentGuardrailEvent.Decision.BLOCKED,
                "reasons": ["candidate_audit_limit_exceeded"],
                "checks": [{"name": "candidate_audit_limit", "passed": False}],
                "content_sha256": "",
            }
        )
    return {"allowed": allowed, "decisions": decisions}


def record_decisions(
    run: AgentRun | None,
    decisions: list[dict],
    *,
    interaction_id: int | None = None,
    source: str = "action_agent",
) -> None:
    """Persist outcomes and check names without duplicating the model's message text."""
    AgentGuardrailEvent.objects.bulk_create(
        [
            AgentGuardrailEvent(
                run=run,
                interaction_id=interaction_id,
                source=source,
                **decision,
            )
            for decision in decisions
        ]
    )
