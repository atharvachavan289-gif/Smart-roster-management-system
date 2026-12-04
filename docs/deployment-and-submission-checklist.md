# Deployment and Submission Checklist

## Before pushing to GitHub

- [ ] Confirm the project starts locally: PostgreSQL, FastAPI and Vite.
- [ ] Run in the backend folder: `python -m compileall app scripts`.
- [ ] Run in the frontend folder: `npm run build`.
- [ ] Confirm Alembic is at the latest revision: `alembic current`.
- [ ] Confirm the December demonstration roster is published with 2,230 assignments and zero open conflicts.
- [ ] Keep the January 4, 2027 change-handling demonstration roster in DRAFT with eight open conflicts and `publish_ready: false`.
- [ ] Verify all five schedule views and CSV export.
- [ ] Remove test databases, local exports containing anything other than fictional data, logs and temporary files from the repository.
- [ ] Confirm `.env`, `.venv`, `node_modules`, `dist` and local database files are ignored by `.gitignore`.
- [ ] Rotate any database password that was ever pasted into chat or screenshots; set production secrets in the hosting provider, not source files.

## Public deployment

- [ ] Create a managed PostgreSQL database and keep its URL private.
- [ ] Deploy FastAPI on a Python-capable host; configure `DATABASE_URL`, `APP_NAME` and allowed CORS origins as host secrets/environment variables.
- [ ] Apply Alembic migrations to the hosted database.
- [ ] Seed the hosted database with fictional sample data only.
- [ ] Deploy the React/Vite frontend as a static site; set `VITE_API_URL` to the hosted API base URL at build time.
- [ ] Configure CORS to allow only the deployed frontend origin.
- [ ] Verify `/health` and `/docs` on the deployed backend.
- [ ] Run a smoke test on the deployed app: master data, roster generation, validation, schedule views and CSV export.
- [ ] If authentication/authorization is not implemented, do not expose real employee data or treat the instance as production-secure. Use fictional assessment data only and restrict access where possible.

## Submission package

- [ ] GitHub repository URL is public and opens without login, if public access is required by the assessor.
- [ ] Deployed application URL opens and contains fictional demo data.
- [ ] 3–5 minute walkthrough is recorded using `docs/demo-video-script.md`.
- [ ] `README.md`, `docs/approach-note.md` and `docs/assessment-requirements-matrix.md` are committed.
- [ ] LinkedIn profile URL is accessible.
- [ ] Recheck the assessment PDF for the exact submission recipient/CC details and subject before sending.
- [ ] Email includes the application URL, GitHub repository, LinkedIn profile and a 2–3 sentence approach summary.

## Known implementation limitations to disclose accurately

- Scheduling is deterministic and greedy; it is not guaranteed to find a globally optimal roster.
- Authentication, role-based access control, notification delivery and cross-midnight shift handling are not implemented.
- A public URL should use only fictional assessment data until security controls are added.
