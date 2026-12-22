"""Typed monthly history records used by synthetic personas and storage."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

from finwise.core.money import validate_non_negative


class HistoryKind(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True)
class MonthlyHistoryEntry:
    record_date: date
    kind: HistoryKind
    category: str
    amount: Decimal

    def __post_init__(self) -> None:
        if not self.category.strip():
            raise ValueError("History category cannot be empty")
        validate_non_negative(self.amount, "amount")
