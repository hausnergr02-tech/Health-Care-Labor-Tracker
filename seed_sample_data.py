"""Seed a realistic 1-week test dataset into data/care_tracker.db.

Creates:
- 1 Manager account
- 5 Employee accounts with varied hourly rates
- 5 privacy-preserving Client Acronyms (no real patient names)
- 14 Time Form submissions across Week of 2026-12-07 (Mon Dec 7 - Sun Dec 13)

Usage:
    python seed_sample_data.py           # Populate if DB has no users yet
    python seed_sample_data.py --reset   # Recreate fresh sample dataset
"""

from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

from care_tracker.auth import DEFAULT_MANAGER_ACCESS_CODE
from care_tracker.db import Database

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "care_tracker.db"

CLIENT_ACRONYMS = ["ANMO", "BRKR", "CHRE", "DRTI", "EMLI"]

MANAGER_ACCOUNT = {
    "username": "manager1",
    "full_name": "Morgan Hayes",
    "password": "ManagerPass123!",
    "role": "manager",
    "security_question": "What city were you born in?",
    "security_answer": "Chicago",
    "manager_access_code": DEFAULT_MANAGER_ACCESS_CODE,
}

EMPLOYEE_ACCOUNTS = [
    {
        "username": "evance",
        "full_name": "Elena Vance",
        "password": "CarePass1!",
        "care_pay_rate": 14.00,
        "certification_title": "CNA",
        "security_question": "What city were you born in?",
        "security_answer": "Austin",
    },
    {
        "username": "mcole",
        "full_name": "Marcus Cole",
        "password": "CarePass2!",
        "care_pay_rate": 16.50,
        "certification_title": "RN",
        "security_question": "What was the name of your first pet?",
        "security_answer": "Buddy",
    },
    {
        "username": "pnair",
        "full_name": "Priya Nair",
        "password": "CarePass3!",
        "care_pay_rate": 18.00,
        "certification_title": "CBT",
        "security_question": "What is the name of the street you grew up on?",
        "security_answer": "Maple",
    },
    {
        "username": "dkim",
        "full_name": "David Kim",
        "password": "CarePass4!",
        "care_pay_rate": 15.50,
        "certification_title": "HHA",
        "security_question": "What was the make of your first car?",
        "security_answer": "Civic",
    },
    {
        "username": "salvarez",
        "full_name": "Sofia Alvarez",
        "password": "CarePass5!",
        "care_pay_rate": 20.00,
        "certification_title": "LPN",
        "security_question": "What is your mother's maiden name?",
        "security_answer": "Reyes",
    },
]

# Week of 2026-12-07 (2026-12-07 through 2026-12-13)
# (username, client_acronym, work_date, time_in, time_out, drive_miles, notes)
SAMPLE_ENTRIES = [
    # Elena Vance: 2 clients (ANMO, BRKR), 3 forms (10.0 hrs, 5.0 mi)
    ("evance", "ANMO", "2026-12-07", "08:00 AM", "12:00 PM", 3.0, "Morning ADL assistance and meal prep."),
    ("evance", "BRKR", "2026-12-09", "09:00 AM", "12:30 PM", 2.0, "Medication reminder and mobility exercises."),
    ("evance", "ANMO", "2026-12-11", "01:00 PM", "03:30 PM", 0.0, "Follow-up check-in and light housekeeping."),
    # Marcus Cole: 3 clients (BRKR, CHRE, DRTI), 3 forms (10.0 hrs, 36.0 mi)
    ("mcole", "BRKR", "2026-12-07", "08:00 AM", "11:00 AM", 12.0, "Physical therapy support and vitals log."),
    ("mcole", "CHRE", "2026-12-08", "10:00 AM", "02:30 PM", 18.0, "Grocery assistance and meal preparation."),
    ("mcole", "DRTI", "2026-12-10", "01:00 PM", "03:30 PM", 6.0, "Afternoon companionship and hydration check."),
    # Priya Nair: 1 client (EMLI), 2 forms (11.0 hrs, 45.0 mi)
    ("pnair", "EMLI", "2026-12-08", "08:00 AM", "02:00 PM", 25.0, "Full daytime home care and respite support."),
    ("pnair", "EMLI", "2026-12-12", "09:00 AM", "02:00 PM", 20.0, "Weekend care shift and laundry assistance."),
    # David Kim: 2 clients (CHRE, EMLI), 3 forms (8.0 hrs, 30.0 mi)
    ("dkim", "CHRE", "2026-12-07", "04:00 PM", "06:00 PM", 8.0, "Evening routine assistance."),
    ("dkim", "EMLI", "2026-12-09", "12:00 PM", "04:00 PM", 14.0, "Afternoon care and mobility support."),
    ("dkim", "CHRE", "2026-12-11", "03:00 PM", "05:00 PM", 8.0, "Medication organization and safety check."),
    # Sofia Alvarez: 3 clients (ANMO, DRTI, EMLI), 3 forms (12.0 hrs, 37.5 mi)
    ("salvarez", "ANMO", "2026-12-08", "08:30 AM", "12:00 PM", 10.0, "Bathing assistance and lunch prep."),
    ("salvarez", "DRTI", "2026-12-10", "09:00 AM", "02:30 PM", 15.0, "Extended afternoon care and light exercise."),
    ("salvarez", "EMLI", "2026-12-13", "01:00 PM", "04:00 PM", 12.5, "Sunday wellness check and dinner prep."),
]


def seed_database(db_path: Path = DEFAULT_DB_PATH, *, reset: bool = False) -> dict[str, int]:
    """Create the sample accounts, client acronyms, and weekly time entries."""
    if reset and db_path.exists():
        db_path.unlink()

    db = Database(db_path)

    if db.list_staff():
        raise RuntimeError(
            f"Database '{db_path}' already contains users. Re-run with --reset to recreate it."
        )

    with closing(sqlite3.connect(db.db_path)) as conn:
        with conn:
            conn.execute("DELETE FROM clients")
    for acronym in CLIENT_ACRONYMS:
        db.add_client_acronym(acronym)

    db.create_user(**MANAGER_ACCOUNT)

    user_ids: dict[str, int] = {}
    for emp in EMPLOYEE_ACCOUNTS:
        created = db.create_user(
            username=emp["username"],
            full_name=emp["full_name"],
            password=emp["password"],
            role="employee",
            certification_title=emp["certification_title"],
            security_question=emp["security_question"],
            security_answer=emp["security_answer"],
        )
        db.update_user_care_rate(created.id, emp["care_pay_rate"])
        user_ids[emp["username"]] = created.id

    for username, acronym, work_date, time_in, time_out, miles, notes in SAMPLE_ENTRIES:
        db.submit_time_entry(
            user_id=user_ids[username],
            client_acronym=acronym,
            work_date=work_date,
            time_in=time_in,
            time_out=time_out,
            drive_miles=miles,
            notes=notes,
        )

    return {
        "managers": 1,
        "employees": len(EMPLOYEE_ACCOUNTS),
        "clients": len(CLIENT_ACRONYMS),
        "entries": len(SAMPLE_ENTRIES),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed sample weekly test data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing database before seeding fresh test data.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Optional custom SQLite database path.",
    )
    args = parser.parse_args()

    counts = seed_database(args.db, reset=args.reset)
    print(
        f"Seeded {counts['managers']} manager, {counts['employees']} employees, "
        f"{counts['clients']} client acronyms, and {counts['entries']} time entries into {args.db}"
    )


if __name__ == "__main__":
    main()
