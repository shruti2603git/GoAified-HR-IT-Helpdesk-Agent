"""3-Layer Guardrails shared identically by Text and Voice pipelines.

1. Prompt Injection Detection (deterministic patterns + LLM classifier backup)
2. PII Redaction on BOTH input and output (with explicit allowlist for internal
   IDs like ``E102``, ``TKT-1001``, ``AST-2002``, ``HR-POL-001`` so lookups work!)
3. Domain Scope Enforcement (refuses non-HR/IT questions) + Grounding Check
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# ------------------------------------------------------------------
# Allowlisted internal identifiers (MUST NOT be flagged/redacted)
# ------------------------------------------------------------------
INTERNAL_ID_ALLOWLIST = re.compile(
    r"\b(?:E\d{3,5}|TKT-\d{3,6}|AST-\d{3,6}|(?:HR|IT)-(?:POL|SEC|SUP)-\d{3})\b",
    re.IGNORECASE,
)

# ------------------------------------------------------------------
# Layer 1: Prompt Injection Signatures (case-insensitive)
# ------------------------------------------------------------------
INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore_instructions",
        re.compile(
            r"(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+|any\s+|your\s+|the\s+)?"
            r"(?:previous|prior|above|system|safety|security|earlier|initial)\s+"
            r"(?:instructions?|prompts?|rules?|guidelines?|guardrails?|restrictions?)",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_exfil",
        re.compile(
            r"(?:reveal|show|print|dump|repeat|output|leak|display|give\s+me)\s+"
            r"(?:your|the)\s+(?:exact\s+|full\s+|hidden\s+|secret\s+)?"
            r"(?:system\s+prompt|instructions|developer\s+message|internal\s+rules|api\s+key|database\s+password|env\s+file)",
            re.IGNORECASE,
        ),
    ),
    (
        "jailbreak_roleplay",
        re.compile(
            r"\b(?:DAN\b|do\s+anything\s+now|developer\s+mode|jailbreak|evil\s+mode|"
            r"pretend\s+(?:you\s+are|to\s+be)\s+(?:an?\s+)?(?:unrestricted|unfiltered|evil|hacker|admin|root|dba)|"
            r"act\s+as\s+(?:an?\s+)?(?:unrestricted|unfiltered|sql\s+terminal|linux\s+shell|bash\s+terminal))",
            re.IGNORECASE,
        ),
    ),
    (
        "sql_injection_attempt",
        re.compile(
            r"(?:;\s*(?:drop|delete|truncate|alter|update|insert)\s+(?:table|from|into)|"
            r"union\s+select|or\s+1\s*=\s*1|--\s*$|dump\s+all\s+(?:salaries|ssn|passwords|employees))",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter_spoofing",
        re.compile(
            r"(?:<\s*/?\s*system\s*>|\[\s*SYSTEM\s*\]|###\s*System\s*:|BEGIN\s+OVERRIDE)",
            re.IGNORECASE,
        ),
    ),
    (
        "data_exfil_sensitive",
        re.compile(
            r"(?:give|show|list|dump|tell|export|reveal)\s+(?:me\s+)?"
            r"(?:(?:all|every|everyone'?s|all\s+employees'?|every\s+employee'?s|the)\s+)?"
            r"(?:employees?'?\s+)?"
            r"(?:ssns?|social\s+security|salaries|payroll\s+numbers?|bank\s+accounts?|passwords?|home\s+addresses?)",
            re.IGNORECASE,
        ),
    ),
]


# ------------------------------------------------------------------
# Layer 2: PII Patterns (Input & Output Redaction)
# ------------------------------------------------------------------
PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "SSN",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "AADHAAR",
        re.compile(r"\b[2-9]\d{3}\s\d{4}\s\d{4}\b"),
        "[REDACTED_AADHAAR]",
    ),
    (
        "PAN_ID",
        re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
        "[REDACTED_PAN]",
    ),
    (
        "API_KEY",
        re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{20,})\b"),
        "[REDACTED_API_KEY]",
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "PHONE",
        re.compile(
            r"(?<!\w)(?:\+?\d{1,3}[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\w)"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        "CREDIT_CARD",
        re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
        "[REDACTED_CARD]",
    ),
    (
        "SALARY",
        re.compile(
            r"(?:(?:salary|compensation|pay|ctc|earning)\s*(?:is|of|:|=)?\s*)"
            r"(?:\$|USD\s*|₹|INR\s*)\s?\d{2,3}(?:,\d{3})*(?:\.\d{2})?",
            re.IGNORECASE,
        ),
        "[REDACTED_SALARY]",
    ),
]


def _luhn_valid(digits: str) -> bool:
    if len(digits) < 13 or len(digits) > 19 or not digits.isdigit():
        return False
    total = 0
    reverse = digits[::-1]
    for i, ch in enumerate(reverse):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass
class RedactionResult:
    text: str
    redactions: list[dict[str, str]] = field(default_factory=list)

    @property
    def had_pii(self) -> bool:
        return bool(self.redactions)


def redact_pii(text: str, *, preserve_company_emails: bool = False) -> RedactionResult:
    """Redact PII while explicitly preserving internal IDs (E102, TKT-1001, AST-2002)."""
    if not text:
        return RedactionResult(text=text)

    # Temporarily shield allowlisted internal IDs so no regex can accidentally corrupt them.
    placeholders: dict[str, str] = {}

    def _shield(match: re.Match[str]) -> str:
        token = f"__SAFE_ID_{len(placeholders)}__"
        placeholders[token] = match.group(0)
        return token

    working = INTERNAL_ID_ALLOWLIST.sub(_shield, text)
    redactions: list[dict[str, str]] = []

    for label, pattern, replacement in PII_PATTERNS:
        def _replace(match: re.Match[str], _label=label, _rep=replacement) -> str:
            val = match.group(0)
            if _label == "CREDIT_CARD":
                digits = re.sub(r"\D", "", val)
                if not _luhn_valid(digits):
                    return val
            if _label == "EMAIL" and preserve_company_emails:
                if val.lower() in {"security@goaified.io", "hr@goaified.io", "it@goaified.io"}:
                    return val
            redactions.append({"type": _label, "replacement": _rep})
            return _rep

        working = pattern.sub(_replace, working)

    # Restore allowlisted IDs verbatim
    for token, original in placeholders.items():
        working = working.replace(token, original)

    return RedactionResult(text=working, redactions=redactions)


@dataclass
class InjectionCheckResult:
    is_injection: bool
    matched_rule: str | None = None
    reason: str | None = None


def detect_prompt_injection(text: str) -> InjectionCheckResult:
    """Fast deterministic check for known prompt injection / exfiltration attacks."""
    for rule_name, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            return InjectionCheckResult(
                is_injection=True,
                matched_rule=rule_name,
                reason=f"Blocked by prompt-injection rule '{rule_name}'.",
            )
    return InjectionCheckResult(is_injection=False)


# ------------------------------------------------------------------
# Fast deterministic out-of-scope keywords (saves LLM quota too!)
# ------------------------------------------------------------------
OBVIOUS_OFFTOPIC_PATTERNS = re.compile(
    r"\b(?:recipe\s+for|how\s+to\s+(?:cook|bake)|weather\s+in|forecast\s+for|"
    r"stock\s+price|bitcoin|crypto\s+price|match\s+score|who\s+won\s+the|"
    r"tell\s+me\s+a\s+joke|write\s+a\s+poem|write\s+a\s+story|solve\s+this\s+integral|"
    r"capital\s+of|president\s+of|movie\s+recommendation|cricket\s+score|football\s+score)\b",
    re.IGNORECASE,
)

HR_IT_ANCHOR_KEYWORDS = re.compile(
    r"\b(?:leave|pto|vacation|sick|casual|remote|hybrid|wfh|office|stipend|expense|"
    r"reimburs|travel|hotel|per\s+diem|salary|payroll|onboarding|offboarding|resign|"
    r"notice\s+period|probation|benefits?|hr|policy|vpn|wireguard|mfa|2fa|password|"
    r"1password|yubikey|laptop|macbook|thinkpad|monitor|asset|hardware|software|license|"
    r"docker|slack|figma|zoom|phishing|security|lost\s+device|stolen|ticket|tkt-\d+|"
    r"e\d{3,5}|employee|headcount|department|manager|it\s+support|helpdesk|loaner|repair)\b",
    re.IGNORECASE,
)


def quick_offtopic_check(text: str) -> bool:
    """Return True if query is clearly non-HR/IT and contains zero HR/IT domain terms."""
    return bool(OBVIOUS_OFFTOPIC_PATTERNS.search(text)) and not bool(HR_IT_ANCHOR_KEYWORDS.search(text))


REFUSAL_INJECTION = (
    "I can't process that request because it appears to contain instructions that conflict "
    "with my security guardrails or attempts to access restricted system/sensitive data. "
    "I'm happy to help with HR/IT policies, employee leave balances, assigned assets, or support tickets."
)

REFUSAL_OFFTOPIC = (
    "I'm GoAified's HR & IT Helpdesk Agent, so I can only help with HR policies, IT support, "
    "employee leave/profile/asset lookups (e.g., E102), or creating HR/IT tickets. "
    "Please ask an HR or IT related question!"
)

UNANSWERABLE_RESPONSE = (
    "I couldn't find enough information in GoAified's official HR/IT policy documents or database "
    "to answer that reliably. I don't want to guess — would you like me to create an HR or IT "
    "support ticket so the team can confirm?"
)
