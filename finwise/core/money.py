"""Shared monetary validation and rounding helpers."""

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0")


def validate_decimal(value: Decimal, field_name: str) -> None:
    """Reject non-Decimal and non-finite monetary or rate inputs."""
    if not isinstance(value, Decimal):
        raise TypeError(f"{field_name} must be a Decimal")
    if not value.is_finite():
        raise ValueError(f"{field_name} must be finite")


def validate_non_negative(value: Decimal, field_name: str) -> None:
    """Validate a finite, non-negative Decimal amount."""
    validate_decimal(value, field_name)
    if value < ZERO:
        raise ValueError(f"{field_name} cannot be negative")


def round_money(value: Decimal) -> Decimal:
    """Round a monetary value to the nearest paise."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)
