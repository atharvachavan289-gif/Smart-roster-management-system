# 3–5 Minute Demo Video Script

Keep the browser zoom at a readable level and use only fictional sample data. Do not show `.env`, database credentials or personal information.

## 0:00–0:30 — Introduce the problem

“RosterOS is a monthly roster management application for an operations team supporting multiple D2C brands. It models employees, pods, brands and processes, while handling client-specific working days and employee availability.”

Show the dashboard. Mention the current sample environment: at least 30 employees, 25 brands, five pods and four processes.

## 0:30–1:10 — Show configuration

Open People & Pods and Brands & Allocations. Briefly show that employees are linked to pods and explicitly allocated to brands/processes. Open Rules & Holidays to show staffing rules, operating calendars and public holidays.

Explain that dedicated single-resource brands can use one employee for multiple processes, while other brands can have several employees and process-specific allocations.

## 1:10–2:00 — Generate, validate and publish

Open Overview. Generate the December 2026 roster for December 1–31 using the configured default shift. Open Conflicts and click Revalidate roster.

State the verified local result: 2,230 assignments and zero open conflicts. Publish the roster and show the published status. Explain that publishing is blocked while open validation errors remain.

## 2:00–2:45 — Schedule views and export

Open Schedule views. Briefly show company-wide, pod-wise, brand-wise, process-wise and employee-wise views. Export the roster CSV and show the resulting columns in Excel (date, employee, brand, process, shift, status and pod).

## 2:45–3:50 — Demonstrate a change after generation

Open the prepared January 4, 2027 change-handling demonstration output or rerun `docs/change-handling-demo.ps1` with the backend running.

Explain: “I generated a draft roster for January 4. After generation, employee SMP001 reported unavailability. I then revalidated the same draft. The system flagged four invalid assignments and four coverage gaps across Customer Support, Abandoned Cart Conversions, Non-Delivery Report Management and Retention. It recorded eight open conflicts and set publish-ready to false. This means an availability change is not silently ignored, and the affected roster cannot be published.”

Show the conflict output and leave this demo roster in DRAFT.

## 3:50–4:15 — Close

“RosterOS combines configurable operating rules, employee constraints, deterministic roster generation, coverage validation, stakeholder schedule views and controlled publishing. The next production steps would be authentication, role-based access, deployment hardening and further scheduling optimisation.”
