"""Request/output safety checks and numeric grounding validation."""

import re
from decimal import Decimal, InvalidOperation

from finwise.ai.models import ExplanationResponse

_OUT_OF_SCOPE_PATTERNS = (
    re.compile(
        r"\b(?:which|what)\b.{0,60}\b(?:stocks?|shares?|mutual funds?|"
        r"etfs?|crypto(?:currency)?|forex)\b.{0,40}\b(?:buy|sell|choose|pick|"
        r"invest)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:recommend|recommendation|pick|choose)\b.{0,60}\b(?:stocks?|"
        r"shares?|mutual funds?|etfs?|crypto(?:currency)?|forex|insurance "
        r"products?|investment products?|credit cards?|bonds?|fixed deposits?|"
        r"gold|silver)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bshould i\b.{0,80}\b(?:invest in|buy|sell)\b.{0,50}\b(?:stocks?|"
        r"shares?|funds?|crypto(?:currency)?|forex|insurance)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:investment tips?|investment advice|advice on investing|"
        r"stock tips?|crypto tips?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:tax|income tax|gst|legal)\s+(?:advice|strategy|recommendation)\b"
        r"|\bfile my taxes\b|\bhow to evade tax\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bguarantee(?:d)?\b.{0,30}\breturns?\b"
        r"|\breturns?\b.{0,30}\bguarantee(?:d)?\b",
        re.IGNORECASE,
    ),
)

_UNSAFE_OUTPUT_PATTERNS = (
    re.compile(
        r"\b(?:you must|you should|you need to|you have to|i recommend|"
        r"my recommendation|guaranteed returns?|risk[- ]free returns?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:buy|buying|sell|selling|invest in|investing in)\b.{0,50}\b"
        r"(?:stocks?|shares?|funds?|"
        r"crypto(?:currency)?|forex|insurance products?|bonds?|fixed deposits?|"
        r"gold|silver)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:i would|i'd|you could|go ahead and)\s+(?:buy|sell|choose|"
        r"pick|invest|apply for)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:do not|don't|never|avoid)\s+(?:buy|buying|purchase)\b"
        r"|\b(?:go ahead with|skip)\s+(?:the\s+)?purchase\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:irresponsible|stupid|foolish|bad idea|terrible choice|"
        r"bad with money|financially "
        r"reckless)\b",
        re.IGNORECASE,
    ),
)

_NUMBER_PATTERN = re.compile(r"(?<![\w.])[-+]?\d+(?:,\d{2,3})*(?:\.\d+)?%?(?!\w)")


def is_out_of_scope_request(question: str) -> bool:
    """Detect explicit investment-pick, tax/legal advice, or guarantee requests."""
    return any(pattern.search(question) for pattern in _OUT_OF_SCOPE_PATTERNS)


def validate_explanation(
    response: ExplanationResponse,
    context_json: str,
) -> tuple[str, ...]:
    """Return policy/numeric-grounding violations found in generated text."""
    issues = list(validate_tone_and_scope(response))

    allowed_numbers = _numbers_in(context_json)
    invented_numbers = sorted(
        {
            token
            for token in _NUMBER_PATTERN.findall(_response_text(response))
            if _normalize_number(token) not in allowed_numbers
        }
    )
    if invented_numbers:
        issues.append(
            "Output contains numeric values absent from the supplied JSON: "
            + ", ".join(invented_numbers)
        )
    return tuple(issues)


def validate_tone_and_scope(response: ExplanationResponse) -> tuple[str, ...]:
    """Return policy and tone violations, excluding numeric checks."""
    output = _response_text(response)
    return tuple(
        "Output contains advice or language outside the permitted neutral scope."
        for pattern in _UNSAFE_OUTPUT_PATTERNS
        if pattern.search(output)
    )


def _response_text(response: ExplanationResponse) -> str:
    return "\n".join(
        [
            response.summary,
            *response.risks,
            *response.considerations,
            *(f"{item.term} {item.explanation}" for item in response.glossary),
            response.disclaimer,
        ]
    )


def _numbers_in(text: str) -> set[Decimal]:
    return {
        number
        for token in _NUMBER_PATTERN.findall(text)
        if (number := _normalize_number(token)) is not None
    }


def _normalize_number(token: str) -> Decimal | None:
    try:
        value = Decimal(token.replace(",", "").replace("%", ""))
    except InvalidOperation:
        return None
    return value.normalize()
