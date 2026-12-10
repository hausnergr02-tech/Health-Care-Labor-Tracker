# In-Home Care Time Tracker

An open-access Python desktop application (built strictly with the Python standard library) for in-home healthcare workers and managers to log weekly care hours, track mileage reimbursement, and generate privacy-preserving weekly labor and client summaries.

## Key Features

- **Account Authentication & Recovery**
  - Log in with username and password (PBKDF2-HMAC-SHA256 salted password hashing).
  - **Create Account** for Employees or Managers (Manager signup requires an organization access code).
  - **Forgot Password?** recovery flow backed by user-selected security questions.
- **Home Navigation & Role Workspaces (`Welcome, <Name>.`)**
  - Signing in opens a Home menu screen before any tabs are open, allowing quick navigation into and out of each section.
- **Employee Portal**
  - **New Time Form**: Choose a client acronym, session date, **Time In**, **Time Out**, drive mileage, and session notes. Total hours are calculated automatically from Time In and Time Out.
  - **Past Time Sheets**: Choose a week to review strictly your own entries, **Time In/Out** total hours, drive mileage, **Hourly Rate**, and calculated gross payment.
- **Manager Portal**
  - **Timesheet Logs**: Choose a reference week and click **Confirm Week** to open the consolidated weekly entries, then switch to **Weekly Labor Summary** (Time In/Out, Hourly Rate, Hourly Pay, Mileage Reimb., Gross Pay) or **Client Summary** (Client Acronym, Sessions, Total Time), and **Download Summary (CSV)**.
  - **Staff & Pay Rates**: Review employee certification titles and update individual hourly pay rates.
  - **Client Acronyms**: Manage approved client acronyms with built-in format validation to keep real patient names out of the database and exports.

## Pay Calculation Formula

```text
Hourly Pay            = Total Hours (Time Out - Time In) × Employee Hourly Rate ($/hr)
Mileage Reimbursement = Drive Miles × Mileage Rate ($0.60/mile default)
Gross Payment         = Hourly Pay + Mileage Reimbursement
```

## Requirements & Running Locally

No third-party packages are required—only Python 3.10+ with standard library `tkinter` and `sqlite3`.

```bash
python app.py
```

### Default Manager Access Code

For initial setup, the default Manager Organization Access Code is:

```text
CARE-MGR-2026
```

You can override it via the `CARE_MANAGER_CODE` environment variable before launch.

### Running Tests

```bash
python -m unittest discover -s tests -v
```

### Seeding Sample Test Data

To populate `data/care_tracker.db` with a 1-week test dataset (1 manager, 5 employees, 5 client acronyms, and 14 time entries):

```bash
python seed_sample_data.py --reset
```

## Privacy Note for GitHub

The `.gitignore` file excludes local SQLite databases (`data/`, `*.db`) and exported CSV summaries (`*.csv`) so organization timesheets are never committed to version control.
