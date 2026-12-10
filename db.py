"""SQLite persistence and weekly dataset queries for In-Home Care Time Tracker."""

from __future__ import annotations

from contextlib import contextmanager
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Iterable, Iterator

from .auth import (
    DEFAULT_MANAGER_ACCESS_CODE,
    get_env_manager_code_override,
    hash_secret,
    normalize_security_answer,
    validate_password,
    validate_username,
    verify_secret,
)
from .calculations import (
    CHOOSE_PLACEHOLDER,
    DEFAULT_MILEAGE_RATE,
    calculate_pay,
    get_week_key,
    normalize_and_validate_acronym,
    parse_time_in_out,
    parse_work_date,
    validate_non_negative_number,
)

DEFAULT_CARE_RATE = 15.00
DEFAULT_SEED_CLIENTS = ("ANMO", "BRKR", "CHRE", "DRTI", "EMLI")


@dataclass(frozen=True)
class User:
    """Authenticated user account."""

    id: int
    username: str
    full_name: str
    role: str
    care_pay_rate: float
    certification_title: str = ""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """SQLite wrapper managing users, clients, settings, and consolidated weekly logs."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL COLLATE NOCASE,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('employee', 'manager')),
                    care_pay_rate REAL NOT NULL DEFAULT 15.0,
                    certification_title TEXT NOT NULL DEFAULT '',
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    security_question TEXT NOT NULL,
                    security_answer_hash TEXT NOT NULL,
                    security_answer_salt TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    acronym TEXT UNIQUE NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS time_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    client_acronym TEXT NOT NULL,
                    work_date TEXT NOT NULL,
                    week_start TEXT NOT NULL,
                    time_in TEXT NOT NULL DEFAULT '',
                    time_out TEXT NOT NULL DEFAULT '',
                    care_hours REAL NOT NULL,
                    drive_miles REAL NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_time_entries_week
                    ON time_entries(week_start, user_id);
                """
            )
            # Lightweight column migrations if upgrading an earlier local DB
            user_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "certification_title" not in user_cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN certification_title TEXT NOT NULL DEFAULT ''"
                )

            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(time_entries)").fetchall()
            }
            if "time_in" not in cols:
                conn.execute("ALTER TABLE time_entries ADD COLUMN time_in TEXT NOT NULL DEFAULT ''")
            if "time_out" not in cols:
                conn.execute("ALTER TABLE time_entries ADD COLUMN time_out TEXT NOT NULL DEFAULT ''")

            self._seed_defaults(conn)

    def _seed_defaults(self, conn: sqlite3.Connection) -> None:
        defaults = {
            "mileage_rate": f"{DEFAULT_MILEAGE_RATE:.2f}",
            "default_care_rate": f"{DEFAULT_CARE_RATE:.2f}",
        }
        for key, value in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )

        existing_code = conn.execute(
            "SELECT value FROM settings WHERE key = 'manager_code_hash'"
        ).fetchone()
        if existing_code is None:
            code_hash, code_salt = hash_secret(DEFAULT_MANAGER_ACCESS_CODE)
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('manager_code_hash', ?)",
                (code_hash,),
            )
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('manager_code_salt', ?)",
                (code_salt,),
            )

        seeded_flag = conn.execute(
            "SELECT value FROM settings WHERE key = 'clients_seeded'"
        ).fetchone()
        if seeded_flag is None:
            now = _utc_now_iso()
            for acronym in DEFAULT_SEED_CLIENTS:
                conn.execute(
                    "INSERT OR IGNORE INTO clients (acronym, active, created_at) VALUES (?, 1, ?)",
                    (acronym, now),
                )
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('clients_seeded', '1')"
            )

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    def _get_setting(self, key: str, fallback: str) -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else fallback

    def _set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def get_mileage_rate(self) -> float:
        return float(self._get_setting("mileage_rate", f"{DEFAULT_MILEAGE_RATE:.2f}"))

    def set_mileage_rate(self, raw_rate: str | float) -> float:
        rate = validate_non_negative_number(raw_rate, "Mileage reimbursement rate")
        self._set_setting("mileage_rate", f"{rate:.2f}")
        return rate

    def get_default_care_rate(self) -> float:
        return float(self._get_setting("default_care_rate", f"{DEFAULT_CARE_RATE:.2f}"))

    def set_default_care_rate(self, raw_rate: str | float) -> float:
        rate = validate_non_negative_number(raw_rate, "Default hourly rate", allow_zero=False)
        self._set_setting("default_care_rate", f"{rate:.2f}")
        return rate

    def verify_manager_access_code(self, provided_code: str) -> bool:
        cleaned = provided_code.strip()
        if not cleaned:
            return False
        env_override = get_env_manager_code_override()
        if env_override is not None:
            return cleaned == env_override
        stored_hash = self._get_setting("manager_code_hash", "")
        stored_salt = self._get_setting("manager_code_salt", "")
        if not stored_hash or not stored_salt:
            return False
        return verify_secret(cleaned, stored_hash, stored_salt)

    def update_manager_access_code(self, new_code: str) -> None:
        cleaned = new_code.strip()
        if len(cleaned) < 6:
            raise ValueError("Manager access code must be at least 6 characters.")
        code_hash, code_salt = hash_secret(cleaned)
        self._set_setting("manager_code_hash", code_hash)
        self._set_setting("manager_code_salt", code_salt)

    # ------------------------------------------------------------------
    # Users & Authentication
    # ------------------------------------------------------------------
    def create_user(
        self,
        *,
        username: str,
        full_name: str,
        password: str,
        role: str,
        security_question: str,
        security_answer: str,
        manager_access_code: str = "",
        certification_title: str = "",
    ) -> User:
        clean_username = validate_username(username)
        clean_name = " ".join(full_name.strip().split())
        if len(clean_name) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        validate_password(password)

        normalized_role = role.strip().lower()
        if normalized_role not in ("employee", "manager"):
            raise ValueError("Role must be either 'employee' or 'manager'.")

        if normalized_role == "manager" and not self.verify_manager_access_code(manager_access_code):
            raise ValueError("Invalid manager organization access code.")

        clean_question = security_question.strip()
        if not clean_question or clean_question == CHOOSE_PLACEHOLDER:
            raise ValueError("Please choose a security question.")
        norm_answer = normalize_security_answer(security_answer)
        clean_cert = " ".join(certification_title.strip().split())

        pw_hash, pw_salt = hash_secret(password)
        ans_hash, ans_salt = hash_secret(norm_answer)
        care_rate = self.get_default_care_rate()

        try:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO users (
                        username, full_name, role, care_pay_rate, certification_title,
                        password_hash, password_salt,
                        security_question, security_answer_hash, security_answer_salt,
                        created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_username,
                        clean_name,
                        normalized_role,
                        care_rate,
                        clean_cert,
                        pw_hash,
                        pw_salt,
                        clean_question,
                        ans_hash,
                        ans_salt,
                        _utc_now_iso(),
                    ),
                )
                user_id = cur.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Username '{clean_username}' is already taken.") from exc

        return User(
            id=int(user_id),
            username=clean_username,
            full_name=clean_name,
            role=normalized_role,
            care_pay_rate=care_rate,
            certification_title=clean_cert,
        )

    def authenticate(self, username: str, password: str) -> User | None:
        cleaned_user = username.strip()
        if not cleaned_user or not password:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, username, full_name, role, care_pay_rate, certification_title,
                       password_hash, password_salt
                FROM users
                WHERE username = ?
                """,
                (cleaned_user,),
            ).fetchone()
        if row is None:
            return None
        if not verify_secret(password, row["password_hash"], row["password_salt"]):
            return None
        return User(
            id=row["id"],
            username=row["username"],
            full_name=row["full_name"],
            role=row["role"],
            care_pay_rate=float(row["care_pay_rate"]),
            certification_title=row["certification_title"] or "",
        )

    def get_user_by_id(self, user_id: int) -> User | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, username, full_name, role, care_pay_rate, certification_title
                FROM users WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return User(
            id=row["id"],
            username=row["username"],
            full_name=row["full_name"],
            role=row["role"],
            care_pay_rate=float(row["care_pay_rate"]),
            certification_title=row["certification_title"] or "",
        )

    def get_security_question(self, username: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT security_question FROM users WHERE username = ?",
                (username.strip(),),
            ).fetchone()
        return row["security_question"] if row else None

    def reset_password(self, username: str, security_answer: str, new_password: str) -> None:
        validate_password(new_password)
        norm_answer = normalize_security_answer(security_answer)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, security_answer_hash, security_answer_salt
                FROM users WHERE username = ?
                """,
                (username.strip(),),
            ).fetchone()
            if row is None:
                raise ValueError("Account not found.")
            if not verify_secret(norm_answer, row["security_answer_hash"], row["security_answer_salt"]):
                raise ValueError("Security answer does not match our records.")
            pw_hash, pw_salt = hash_secret(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
                (pw_hash, pw_salt, row["id"]),
            )

    def list_staff(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, username, full_name, role, care_pay_rate, certification_title, created_at
                FROM users
                ORDER BY role ASC, full_name COLLATE NOCASE ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def update_user_care_rate(self, user_id: int, raw_rate: str | float) -> float:
        rate = validate_non_negative_number(raw_rate, "Hourly rate", allow_zero=False)
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE users SET care_pay_rate = ? WHERE id = ?",
                (rate, user_id),
            )
            if cur.rowcount == 0:
                raise ValueError("Staff member not found.")
        return rate

    def update_user_certification(self, user_id: int, certification_title: str) -> str:
        cleaned = " ".join(certification_title.strip().split())
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE users SET certification_title = ? WHERE id = ?",
                (cleaned, user_id),
            )
            if cur.rowcount == 0:
                raise ValueError("Staff member not found.")
        return cleaned

    # ------------------------------------------------------------------
    # Client Acronyms (Privacy-Preserving)
    # ------------------------------------------------------------------
    def list_clients(self, *, active_only: bool = True) -> list[dict]:
        query = "SELECT id, acronym, active, created_at FROM clients"
        if active_only:
            query += " WHERE active = 1"
        query += " ORDER BY acronym ASC"
        with self._connect() as conn:
            rows = conn.execute(query).fetchall()
        return [dict(r) for r in rows]

    def add_client_acronym(self, raw_acronym: str) -> str:
        acronym = normalize_and_validate_acronym(raw_acronym)
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO clients (acronym, active, created_at) VALUES (?, 1, ?)",
                    (acronym, _utc_now_iso()),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Client acronym '{acronym}' already exists.") from exc
        return acronym

    def set_client_active(self, client_id: int, active: bool) -> None:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE clients SET active = ? WHERE id = ?",
                (1 if active else 0, client_id),
            )
            if cur.rowcount == 0:
                raise ValueError("Client record not found.")

    # ------------------------------------------------------------------
    # Time Entries & Consolidated Weekly Datasets
    # ------------------------------------------------------------------
    def submit_time_entry(
        self,
        *,
        user_id: int,
        client_acronym: str,
        work_date: str,
        time_in: str,
        time_out: str,
        drive_miles: str | float,
        notes: str = "",
    ) -> dict:
        if client_acronym.strip() == CHOOSE_PLACEHOLDER:
            raise ValueError("Please choose a client acronym before submitting.")

        acronym = normalize_and_validate_acronym(client_acronym)
        parsed_date = parse_work_date(work_date)
        week_start = get_week_key(parsed_date)
        norm_in, norm_out, care_hrs = parse_time_in_out(time_in, time_out)
        miles = validate_non_negative_number(drive_miles, "Drive mileage (miles)")
        clean_notes = notes.strip()

        with self._connect() as conn:
            client_row = conn.execute(
                "SELECT id, active FROM clients WHERE acronym = ?",
                (acronym,),
            ).fetchone()
            if client_row is None or not client_row["active"]:
                raise ValueError(
                    f"Client acronym '{acronym}' is not active. Ask a manager to register it."
                )

            cur = conn.execute(
                """
                INSERT INTO time_entries (
                    user_id, client_acronym, work_date, week_start,
                    time_in, time_out, care_hours, drive_miles, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    acronym,
                    parsed_date.isoformat(),
                    week_start,
                    norm_in,
                    norm_out,
                    care_hrs,
                    miles,
                    clean_notes,
                    _utc_now_iso(),
                ),
            )
            entry_id = cur.lastrowid

        return {
            "id": entry_id,
            "user_id": user_id,
            "client_acronym": acronym,
            "work_date": parsed_date.isoformat(),
            "week_start": week_start,
            "time_in": norm_in,
            "time_out": norm_out,
            "care_hours": care_hrs,
            "drive_miles": miles,
            "notes": clean_notes,
        }

    def get_employee_weeks(self, user_id: int) -> list[str]:
        """Return distinct week_start keys (newest first) for a single employee."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT week_start
                FROM time_entries
                WHERE user_id = ?
                ORDER BY week_start DESC
                """,
                (user_id,),
            ).fetchall()
        return [r["week_start"] for r in rows]

    def get_employee_week_sheet(self, user_id: int, week_start: str) -> dict:
        """Return strictly one employee's entries and pay calculation for a week."""
        user = self.get_user_by_id(user_id)
        if user is None:
            raise ValueError("Employee account not found.")

        mileage_rate = self.get_mileage_rate()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, work_date, client_acronym, time_in, time_out, care_hours, drive_miles, notes
                FROM time_entries
                WHERE user_id = ? AND week_start = ?
                ORDER BY work_date ASC, id ASC
                """,
                (user_id, week_start),
            ).fetchall()

        entries = [dict(r) for r in rows]
        total_care_hours = round(sum(e["care_hours"] for e in entries), 2)
        total_miles = round(sum(e["drive_miles"] for e in entries), 2)
        pay = calculate_pay(
            care_hours=total_care_hours,
            care_rate=user.care_pay_rate,
            drive_miles=total_miles,
            mileage_rate=mileage_rate,
        )
        return {
            "week_start": week_start,
            "employee_name": user.full_name,
            "care_pay_rate": user.care_pay_rate,
            "mileage_rate": mileage_rate,
            "total_care_hours": total_care_hours,
            "total_miles": total_miles,
            **pay,
            "entries": entries,
        }

    def get_all_weeks(self) -> list[str]:
        """Return all distinct week_start keys across all employees (newest first)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT week_start FROM time_entries ORDER BY week_start DESC"
            ).fetchall()
        return [r["week_start"] for r in rows]

    def get_weekly_labor_summary(self, week_start: str) -> tuple[list[dict], dict]:
        """Aggregate consolidated weekly dataset by employee for managers."""
        mileage_rate = self.get_mileage_rate()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    u.id AS user_id,
                    u.full_name AS employee_name,
                    u.username AS username,
                    u.care_pay_rate AS care_pay_rate,
                    ROUND(SUM(t.care_hours), 2) AS care_hours,
                    ROUND(SUM(t.drive_miles), 2) AS drive_miles,
                    COUNT(t.id) AS sessions
                FROM time_entries t
                JOIN users u ON u.id = t.user_id
                WHERE t.week_start = ?
                GROUP BY u.id
                ORDER BY u.full_name COLLATE NOCASE ASC
                """,
                (week_start,),
            ).fetchall()

        summary_rows: list[dict] = []
        totals = {
            "sessions": 0,
            "care_hours": 0.0,
            "drive_miles": 0.0,
            "care_pay": 0.0,
            "mileage_reimbursement": 0.0,
            "gross_pay": 0.0,
        }

        for r in rows:
            care_hrs = float(r["care_hours"] or 0.0)
            miles = float(r["drive_miles"] or 0.0)
            rate = float(r["care_pay_rate"])
            pay = calculate_pay(care_hrs, rate, miles, mileage_rate)

            item = {
                "user_id": r["user_id"],
                "employee_name": r["employee_name"],
                "username": r["username"],
                "sessions": int(r["sessions"]),
                "care_hours": care_hrs,
                "drive_miles": miles,
                "care_pay_rate": rate,
                "mileage_rate": mileage_rate,
                **pay,
            }
            summary_rows.append(item)

            totals["sessions"] += item["sessions"]
            totals["care_hours"] = round(totals["care_hours"] + care_hrs, 2)
            totals["drive_miles"] = round(totals["drive_miles"] + miles, 2)
            totals["care_pay"] = round(totals["care_pay"] + pay["care_pay"], 2)
            totals["mileage_reimbursement"] = round(
                totals["mileage_reimbursement"] + pay["mileage_reimbursement"], 2
            )
            totals["gross_pay"] = round(totals["gross_pay"] + pay["gross_pay"], 2)

        return summary_rows, totals

    def get_weekly_client_summary(self, week_start: str) -> tuple[list[dict], dict]:
        """Aggregate consolidated weekly dataset by client acronym for managers."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    client_acronym,
                    COUNT(id) AS sessions,
                    ROUND(SUM(care_hours), 2) AS care_hours
                FROM time_entries
                WHERE week_start = ?
                GROUP BY client_acronym
                ORDER BY client_acronym ASC
                """,
                (week_start,),
            ).fetchall()

        client_rows = [
            {
                "client_acronym": r["client_acronym"],
                "sessions": int(r["sessions"]),
                "care_hours": float(r["care_hours"] or 0.0),
            }
            for r in rows
        ]
        return client_rows, {
            "client_count": len(client_rows),
            "sessions": sum(r["sessions"] for r in client_rows),
            "care_hours": round(sum(r["care_hours"] for r in client_rows), 2),
        }

    def get_weekly_clients(self, week_start: str) -> list[str]:
        """Return distinct client acronyms logged during a given week."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT client_acronym
                FROM time_entries
                WHERE week_start = ?
                ORDER BY client_acronym ASC
                """,
                (week_start,),
            ).fetchall()
        return [r["client_acronym"] for r in rows]

    def get_weekly_client_entries(self, week_start: str, client_acronym: str) -> list[dict]:
        """Return all employee sessions for a specific client acronym in a given week."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    t.id,
                    t.work_date,
                    u.full_name AS employee_name,
                    t.client_acronym,
                    t.time_in,
                    t.time_out,
                    t.care_hours,
                    t.notes
                FROM time_entries t
                JOIN users u ON u.id = t.user_id
                WHERE t.week_start = ? AND t.client_acronym = ?
                ORDER BY t.work_date ASC, u.full_name COLLATE NOCASE ASC, t.id ASC
                """,
                (week_start, client_acronym),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_weekly_raw_entries(self, week_start: str) -> list[dict]:
        """Return all session logs across employees for a given week (manager view)."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    t.id,
                    t.work_date,
                    u.full_name AS employee_name,
                    t.client_acronym,
                    t.time_in,
                    t.time_out,
                    t.care_hours,
                    t.drive_miles,
                    t.notes
                FROM time_entries t
                JOIN users u ON u.id = t.user_id
                WHERE t.week_start = ?
                ORDER BY t.work_date ASC, u.full_name COLLATE NOCASE ASC, t.id ASC
                """,
                (week_start,),
            ).fetchall()
        return [dict(r) for r in rows]


def export_rows_to_csv(
    filepath: str | Path,
    headers: Iterable[str],
    rows: Iterable[Iterable[object]],
) -> Path:
    """Write summary rows to a UTF-8 CSV file."""
    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(list(headers))
        for row in rows:
            writer.writerow(list(row))
    return target
