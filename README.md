# Smart Roster Management System

A browser-based monthly roster planning tool built for the DataStraw Tech internship assessment. It uses **FastAPI + SQLAlchemy + PostgreSQL** for the backend and **React + TypeScript + Vite** for the browser interface.

## Features

- Employee, brand, process, pod and pod-lead management.
- Direct employee/brand/process allocations, including dedicated single-resource brands and multi-resource brands.
- Employee availability, recurring weekly offs, planned leave and comp-off handling.
- Global and brand-specific public holidays, brand operating calendars and process-specific working rules.
- Minimum and maximum staffing rules by brand, process and day of week.
- Deterministic monthly roster generation, manual assignment management and cross-roster overlap checks.
- Validation for availability, employment dates, weekly offs, approved leave/comp-off, operating hours, shift overlap, weekly capacity and minimum coverage.
- Conflict records, resolution workflow and publish protection while open errors remain.
- Company-wide, pod-wise, brand-wise, process-wise and employee-wise schedule views.
- CSV roster export.
- Fictional sample data with at least 30 employees, 25 brands, five pods and four processes. The current local database showed 33 active employee records after adding relief resources.

## Project structure

```text
smart-roster-management-complete/
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── routers/
│   │   ├── schemas/
│   │   ├── services/scheduling.py
│   │   └── main.py
│   ├── migrations/
│   ├── scripts/seed_demo.py
│   ├── .env.example
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── .env.example
│   └── package.json
├── docs/
│   ├── approach-note.md
│   ├── assessment-requirements-matrix.md
│   ├── demo-video-script.md
│   ├── deployment-and-submission-checklist.md
│   └── change-handling-demo.ps1
└── README.md
```

## Windows setup

### 1. PostgreSQL

Create a PostgreSQL database named `smart_roster_management` (or choose another name and use it consistently in the connection string). Keep your database username and password private. Before applying migrations to a database that already contains data, take a database backup.

### 2. Backend

Open PowerShell in the project root:

```powershell
cd .\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `backend\.env` and set `DATABASE_URL`. Example:

```dotenv
DATABASE_URL=postgresql+psycopg://postgres:YOUR_URL_ENCODED_PASSWORD@localhost:5432/smart_roster_management
```

URL-encode reserved characters in the password (for example, `@` becomes `%40`). Do not commit `.env` to GitHub.

Apply migrations and load the fictional sample data into a new/empty demo database:

```powershell
alembic upgrade head
python -m scripts.seed_demo
```

The seed script is designed to be rerun without duplicating its named sample records. Start the API:

```powershell
uvicorn app.main:app --reload
```

Backend URLs:

- API: `http://127.0.0.1:8000`
- Swagger: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

Leave this terminal open while using the frontend.

### 3. Frontend

Open a second PowerShell terminal in the project root:

```powershell
cd .\frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open the Vite URL printed in the terminal, normally `http://localhost:5173`. The default `VITE_API_URL` is `http://127.0.0.1:8000`.

To verify a production build:

```powershell
npm run build
```

The static bundle is written to `frontend\dist`.

## Suggested demonstration flow

1. Start PostgreSQL, run migrations and seed the demo database.
2. Start FastAPI and Vite in separate terminals.
3. Show the dashboard and master data (employees, brands, processes and pods).
4. Generate the December 2026 draft roster for `2026-12-01` through `2026-12-31` with the configured default shift.
5. Run **Revalidate roster**. In the verified local run, the roster contained **2,230 assignments and zero open conflicts**.
6. Publish the December draft and show the published status.
7. Show all five schedule views and export the roster CSV.
8. Demonstrate a post-generation employee availability change using `docs/change-handling-demo.ps1`. In the verified local run, employee `SMP001` became unavailable on `2027-01-04`; validation reported **4 assignment issues, 4 coverage gaps, 8 open conflicts** and `publish_ready: false`. Keep this January demonstration roster as draft; it is deliberately invalid to prove that changes are detected and publishing is blocked.

## Main API groups

| Area | Routes |
|---|---|
| Employees | `/employees` |
| Brands | `/brands` |
| Processes | `/processes` |
| Pods | `/pods` |
| Resource mapping | `/allocations/*` |
| Availability | `/availability` |
| Weekly offs | `/weekly-offs` |
| Leave / comp-off | `/leaves` |
| Operating calendar | `/operating-calendar` |
| Public holidays | `/public-holidays` |
| Staffing rules | `/staffing-rules` |
| Rosters | `/rosters` |
| Manual assignments | `/roster-assignments` |
| Generate monthly roster | `POST /rosters/generate` |
| Validate roster | `POST /rosters/{roster_id}/validate` |
| List conflicts | `GET /rosters/{roster_id}/conflicts` |
| Resolve conflict | `PATCH /rosters/conflicts/{conflict_id}/resolve` |
| Publish roster | `POST /rosters/{roster_id}/publish` |
| Schedule views | `/rosters/{roster_id}/views/{company|pods|brands|processes|employees}` |
| CSV export | `GET /rosters/{roster_id}/export.csv` |
| Dashboard summary | `GET /dashboard/summary` |

Full request/response schemas are in Swagger.

## Scheduling approach and assumptions

The scheduling engine is deterministic and greedy. It finds employees explicitly allocated to each brand/process, filters them against employment dates, availability, weekly offs, approved leave/comp-off, operating rules, shift overlap and weekly capacity, then ranks eligible candidates by current weekly hours, scheduled days and employee ID. It assigns until minimum coverage is reached or no valid candidate remains. A coverage gap is recorded instead of silently creating an invalid assignment.

Same-time process responsibilities for a dedicated employee on the same brand may be treated as a shared work block; independent overlapping shifts are rejected. Specific-date availability takes precedence over recurring weekday availability. The operating calendar and staffing rules determine whether a brand/process is expected to operate on a date.

This is a transparent greedy scheduler, not a globally optimal constraint solver. See [`docs/approach-note.md`](docs/approach-note.md) for the architecture and answers to the assessment's design questions.

## Verified local demonstration results

The following results were observed in the user's local PostgreSQL application on December 4, 2026:

| Demonstration | Result |
|---|---:|
| December 2026 generated assignments | 2,230 |
| December 2026 open conflicts after revalidation | 0 |
| December 2026 roster status | Published |
| January 4, 2027 change demo assignments checked | 101 |
| Assignment-level availability issues after change | 4 |
| Resulting coverage gaps | 4 |
| Total open conflicts after change | 8 |
| January demo publish-ready | False |

The January change demo intentionally leaves the employee unavailable after the roster has been generated. The validator reports both invalid assignments and the resulting lost process coverage; the roster remains draft and publishing is blocked.

## Checks and limitations

The user successfully ran the backend migrations and seed script against local PostgreSQL, started the FastAPI API and React development server, generated and revalidated the December roster, published it, opened the schedule views, exported the CSV, and ran the January change-handling demonstration. Run `python -m compileall app` and `npm run build` again after any local source edits before submission. A production frontend build and public deployment are not claimed as complete here.

The scheduler is deterministic but greedy, so it does not guarantee a globally optimal schedule. The application does not include authentication/role-based access control, notification delivery, cross-midnight shifts or a mathematical optimisation solver. Do not expose it to real employee data on a public URL without adding authentication, authorization, secret management and appropriate security controls. Use only fictional assessment data in the public demo.

## Repository and submission

See:

- [`docs/assessment-requirements-matrix.md`](docs/assessment-requirements-matrix.md) for requirement-to-evidence mapping.
- [`docs/demo-video-script.md`](docs/demo-video-script.md) for a 3–5 minute walkthrough.
- [`docs/deployment-and-submission-checklist.md`](docs/deployment-and-submission-checklist.md) for local verification, deployment and submission tasks.
