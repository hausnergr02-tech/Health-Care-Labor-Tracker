"""Unit tests for In-Home Care Time Tracker core logic and persistence."""

from __future__ import annotations

import csv
from pathlib import Path
import tempfile
import unittest

from care_tracker.auth import DEFAULT_MANAGER_ACCESS_CODE
from care_tracker.calculations import (
    CHOOSE_PLACEHOLDER,
    calculate_pay,
    format_time_12h,
    format_week_label,
    get_week_key,
    normalize_and_validate_acronym,
    parse_time_in_out,
)
from care_tracker.db import Database, export_rows_to_csv
from seed_sample_data import seed_database


class CareTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_care.db"
        self.db = Database(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_pay_calculation_matches_spec_example(self) -> None:
        result = calculate_pay(care_hours=10, care_rate=14, drive_miles=5, mileage_rate=0.6)
        self.assertEqual(result["care_pay"], 140.0)
        self.assertEqual(result["mileage_reimbursement"], 3.0)
        self.assertEqual(result["gross_pay"], 143.0)

    def test_time_in_out_parsing_and_choose_validation(self) -> None:
        t_in = format_time_12h("08", "30", "AM", "Time In")
        t_out = format_time_12h("01", "00", "PM", "Time Out")
        norm_in, norm_out, hours = parse_time_in_out(t_in, t_out)
        self.assertEqual(norm_in, "08:30 AM")
        self.assertEqual(norm_out, "01:00 PM")
        self.assertEqual(hours, 4.5)

        with self.assertRaises(ValueError):
            format_time_12h(CHOOSE_PLACEHOLDER, "00", "AM", "Time In")
        with self.assertRaises(ValueError):
            parse_time_in_out("02:00 PM", "01:00 PM")

    def test_acronym_validation_blocks_full_names(self) -> None:
        self.assertEqual(normalize_and_validate_acronym(" josm "), "JOSM")
        self.assertEqual(normalize_and_validate_acronym("anmo"), "ANMO")
        with self.assertRaises(ValueError):
            normalize_and_validate_acronym("Jane Doe")
        with self.assertRaises(ValueError):
            normalize_and_validate_acronym("A")

    def test_auth_and_password_recovery(self) -> None:
        emp = self.db.create_user(
            username="alice",
            full_name="Alice Carter",
            password="password123",
            role="employee",
            security_question="What city were you born in?",
            security_answer="Austin",
        )
        self.assertEqual(emp.role, "employee")
        self.assertIsNotNone(self.db.authenticate("alice", "password123"))
        self.assertIsNone(self.db.authenticate("alice", "wrongpass"))

        with self.assertRaises(ValueError):
            self.db.create_user(
                username="badchoice",
                full_name="Test User",
                password="password123",
                role="employee",
                security_question=CHOOSE_PLACEHOLDER,
                security_answer="Austin",
            )

        with self.assertRaises(ValueError):
            self.db.create_user(
                username="badmgr",
                full_name="Bad Manager",
                password="password123",
                role="manager",
                security_question="What city were you born in?",
                security_answer="Boston",
                manager_access_code="WRONG-CODE",
            )

        mgr = self.db.create_user(
            username="mgr1",
            full_name="Morgan Lee",
            password="password123",
            role="manager",
            security_question="What city were you born in?",
            security_answer="Denver",
            manager_access_code=DEFAULT_MANAGER_ACCESS_CODE,
        )
        self.assertEqual(mgr.role, "manager")

        self.assertEqual(self.db.get_security_question("alice"), "What city were you born in?")
        with self.assertRaises(ValueError):
            self.db.reset_password("alice", "WrongCity", "newpass456")

        self.db.reset_password("alice", "  austin ", "newpass456")
        self.assertIsNone(self.db.authenticate("alice", "password123"))
        self.assertIsNotNone(self.db.authenticate("alice", "newpass456"))

    def test_weekly_consolidation_isolation_and_summaries(self) -> None:
        emp1 = self.db.create_user(
            username="emp1",
            full_name="Jordan Blake",
            password="secret123",
            role="employee",
            security_question="Q",
            security_answer="A",
        )
        emp2 = self.db.create_user(
            username="emp2",
            full_name="Taylor Reed",
            password="secret123",
            role="employee",
            security_question="Q",
            security_answer="A",
        )
        self.db.update_user_care_rate(emp1.id, 14.0)
        self.db.update_user_care_rate(emp2.id, 18.0)
        self.db.add_client_acronym("JOSM")

        with self.assertRaises(ValueError):
            self.db.submit_time_entry(
                user_id=emp1.id,
                client_acronym=CHOOSE_PLACEHOLDER,
                work_date="2026-12-08",
                time_in="08:00 AM",
                time_out="12:00 PM",
                drive_miles=3,
            )

        self.db.submit_time_entry(
            user_id=emp1.id,
                client_acronym="JOSM",
            work_date="2026-12-08",
            time_in="08:00 AM",
            time_out="02:00 PM",
            drive_miles=3,
            notes="Morning care",
        )
        self.db.submit_time_entry(
            user_id=emp1.id,
            client_acronym="ANMO",
            work_date="2026-12-10",
            time_in="01:00 PM",
            time_out="05:00 PM",
            drive_miles=2,
            notes="Afternoon care",
        )
        self.db.submit_time_entry(
            user_id=emp2.id,
            client_acronym="JOSM",
            work_date="2026-12-09",
            time_in="09:00 AM",
            time_out="02:00 PM",
            drive_miles=10,
            notes="Evening visit",
        )

        week_key = get_week_key("2026-12-08")
        self.assertEqual(week_key, "2026-12-07")
        self.assertIn("2026-12-07", format_week_label(week_key))

        sheet1 = self.db.get_employee_week_sheet(emp1.id, week_key)
        self.assertEqual(len(sheet1["entries"]), 2)
        self.assertEqual(sheet1["total_care_hours"], 10.0)
        self.assertEqual(sheet1["total_miles"], 5.0)
        self.assertEqual(sheet1["gross_pay"], 143.0)

        labor_rows, labor_totals = self.db.get_weekly_labor_summary(week_key)
        self.assertEqual(len(labor_rows), 2)
        self.assertEqual(labor_totals["care_hours"], 15.0)
        self.assertEqual(labor_totals["drive_miles"], 15.0)
        self.assertEqual(labor_totals["gross_pay"], 239.0)

        client_rows, client_totals = self.db.get_weekly_client_summary(week_key)
        self.assertEqual(client_totals["client_count"], 2)
        self.assertEqual(client_totals["care_hours"], 15.0)
        jd_row = next(r for r in client_rows if r["client_acronym"] == "JOSM")
        self.assertEqual(jd_row["care_hours"], 11.0)
        self.assertEqual(jd_row["sessions"], 2)
        self.assertNotIn("employees", jd_row)

        csv_path = Path(self.temp_dir.name) / "labor.csv"
        export_rows_to_csv(
            csv_path,
            ["Employee", "Time In/Out (hrs)", "Gross Pay"],
            [[r["employee_name"], r["care_hours"], r["gross_pay"]] for r in labor_rows],
        )
        with csv_path.open("r", encoding="utf-8") as handle:
            parsed = list(csv.reader(handle))
        self.assertEqual(len(parsed), 3)
        self.assertEqual(parsed[0], ["Employee", "Time In/Out (hrs)", "Gross Pay"])

    def test_seed_sample_data_populates_week(self) -> None:
        seeded_path = Path(self.temp_dir.name) / "seeded.db"
        counts = seed_database(seeded_path, reset=True)
        self.assertEqual(
            counts,
            {"managers": 1, "employees": 5, "clients": 5, "entries": 14},
        )
        db = Database(seeded_path)
        self.assertEqual(len(db.list_clients(active_only=True)), 5)
        labor_rows, labor_totals = db.get_weekly_labor_summary("2026-12-07")
        self.assertEqual(len(labor_rows), 5)
        self.assertEqual(labor_totals["care_hours"], 51.0)
        self.assertEqual(labor_totals["drive_miles"], 153.5)
        self.assertEqual(labor_totals["gross_pay"], 959.1)

        client_rows, client_totals = db.get_weekly_client_summary("2026-12-07")
        self.assertEqual(client_totals["client_count"], 5)
        self.assertEqual(client_totals["care_hours"], 51.0)
        self.assertEqual(len(client_rows), 5)


if __name__ == "__main__":
    unittest.main()
