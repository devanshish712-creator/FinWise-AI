"""Validated AI response and service result models."""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from finwise.ai.constants import DISCLAIMER


class GlossaryTerm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    term: str = Field(min_length=1, max_length=80)
    explanation: str = Field(min_length=1, max_length=500)


class ExplanationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    summary: str = Field(min_length=10, max_length=1200)
    risks: list[str] = Field(max_length=5)
    considerations: list[str] = Field(max_length=5)
    glossary: list[GlossaryTerm] = Field(min_length=3, max_length=5)
    disclaimer: str = Field(default=DISCLAIMER, max_length=300)

    @field_validator("glossary")
    @classmethod
    def require_core_terms(cls, terms: list[GlossaryTerm]) -> list[GlossaryTerm]:
        required_terms = {"emi", "emergency fund", "opportunity cost"}
        supplied_terms = {term.term.casefold() for term in terms}
        if not required_terms.issubset(supplied_terms):
            raise ValueError(
                "Glossary must include EMI, emergency fund, and opportunity cost"
            )
        return terms


@dataclass(frozen=True)
class ExplanationOutcome:
    response: ExplanationResponse
    status: Literal["ok", "refused", "fallback"]
    detail: str | None = None
