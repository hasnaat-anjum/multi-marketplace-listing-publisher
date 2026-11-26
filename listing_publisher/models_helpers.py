"""Small shared helpers for the models."""

from __future__ import annotations

from datetime import date


def validate_iso_date(value: str, field_name: str = "date") -> str:
    """Return the value unchanged if it is a valid YYYY-MM-DD date,
    otherwise raise ValueError."""
    try:
        date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError(
            f"{field_name} must be a date in YYYY-MM-DD format, got {value!r}"
        ) from None
    return value
