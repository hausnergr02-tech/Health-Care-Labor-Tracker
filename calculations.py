"""Week grouping, acronym validation, time-in/out parsing, and pay helpers."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import re

CHOOSE_PLACEHOLDER = "Choose"
DEFAULT_MILEAGE_RATE = 0.60
ACRONYM_PATTERN = re.compile(r"^[A-Z]{4}$")

HOURS_12 = [f"{h:02d}" for h in range(1, 13)]
MINUTES_STEP_5 = [f"{m:02d}" for m in range(0, 60, 5)]
PERIODS_AM_PM = ["AM", "PM"]


def parse_work_date(date_str: str) -> date:
    """Parse a YYYY-MM-DD date string into a date object."""
    cleaned = date_str.strip()
    try:
        return datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Work date must use YYYY-MM-DD format (e.g. 2026-12-08).") from exc


def format_time_12h(hour: str, minute: str, period: str, label: str = "Time") -> str:
    """Validate time dropdown selections and format as 'HH:MM AM/PM'."""
    if hour == CHOOSE_PLACEHOLDER or minute == CHOOSE_PLACEHOLDER or period == CHOOSE_PLACEHOLDER:
        raise ValueError(f"Please choose a valid {label} (Hour, Minute, and AM/PM).")
    candidate = f"{hour.strip()}:{minute.strip()} {period.strip().upper()}"
    try:
        parsed = datetime.strptime(candidate, "%I:%M %p")
    except ValueError as exc:
        raise ValueError(f"{label} must be a valid 12-hour time.") from exc
    return parsed.strftime("%I:%M %p")


def parse_time_in_out(time_in: str, time_out: str) -> tuple[str, str, float]:
    """Parse Time In and Time Out strings ('HH:MM AM/PM') and return total hours."""
    try:
        t_in = datetime.strptime(time_in.strip().upper(), "%I:%M %p")
    except ValueError as exc:
        raise ValueError("Time In must use HH:MM AM/PM format (e.g. 08:00 AM).") from exc

    try:
        t_out = datetime.strptime(time_out.strip().upper(), "%I:%M %p")
    except ValueError as exc:
        raise ValueError("Time Out must use HH:MM AM/PM format (e.g. 12:00 PM).") from exc

    delta_minutes = int((t_out - t_in).total_seconds() // 60)
    if delta_minutes <= 0:
        raise ValueError("Time Out must be later than Time In on the same day.")

    hours = round(delta_minutes / 60.0, 2)
    return t_in.strftime("%I:%M %p"), t_out.strftime("%I:%M %p"), hours


def get_week_bounds(work_date: date | str) -> tuple[date, date]:
    """Return (monday, sunday) bounds for the week containing work_date."""
    parsed = parse_work_date(work_date) if isinstance(work_date, str) else work_date
    week_start = parsed - timedelta(days=parsed.weekday())
    week_end = week_start + timedelta(days=6)
    return week_start, week_end


def get_week_key(work_date: date | str) -> str:
    """Return the ISO YYYY-MM-DD Monday key identifying the week."""
    week_start, _ = get_week_bounds(work_date)
    return week_start.isoformat()


def format_week_label(week_start_str: str) -> str:
    """Format a human-readable weekly label from a Monday YYYY-MM-DD key."""
    week_start, week_end = get_week_bounds(week_start_str)
    return (
        f"Week of {week_start.isoformat()} "
        f"({week_start.strftime('%b %d')} - {week_end.strftime('%b %d, %Y')})"
    )


def normalize_and_validate_acronym(raw_acronym: str) -> str:
    """Validate and normalize a client acronym so no full names or spaces are stored."""
    normalized = raw_acronym.strip().upper()
    if not normalized or " " in normalized:
        raise ValueError(
            "Client identifier must be a four-letter acronym (e.g., JOSM)."
        )
    alnum_count = sum(1 for ch in normalized if ch.isalnum())
    if alnum_count < 2 or not ACRONYM_PATTERN.match(normalized):
        raise ValueError(
            "Client acronym must contain exactly four letters (e.g., JOSM)."
        )
    return normalized


def validate_non_negative_number(
    raw_value: str | float, field_name: str, *, allow_zero: bool = True
) -> float:
    """Parse and validate a non-negative numeric input."""
    try:
        value = float(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc

    if value < 0 or (not allow_zero and value <= 0):
        comparator = "greater than 0" if not allow_zero else "0 or greater"
        raise ValueError(f"{field_name} must be {comparator}.")
    return round(value, 2)


def calculate_pay(
    care_hours: float,
    care_rate: float,
    drive_miles: float,
    mileage_rate: float = DEFAULT_MILEAGE_RATE,
) -> dict[str, float]:
    """Calculate hourly pay, mileage reimbursement, and total gross pay.

    Formula:
        care_pay = care_hours * care_rate
        mileage_reimbursement = drive_miles * mileage_rate (default $0.60/mile)
        gross_pay = care_pay + mileage_reimbursement
    """
    care_pay = round(care_hours * care_rate, 2)
    mileage_reimbursement = round(drive_miles * mileage_rate, 2)
    gross_pay = round(care_pay + mileage_reimbursement, 2)
    return {
        "care_pay": care_pay,
        "mileage_reimbursement": mileage_reimbursement,
        "gross_pay": gross_pay,
    }
