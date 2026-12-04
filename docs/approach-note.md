# Approach Note — Smart Roster Management System

## 1. Data model and relationships

The system uses relational entities for employees, brands, processes and operational pods. Link tables model pod membership, employee capabilities, brand/process configuration and direct employee-to-brand/process allocations. A `StaffingRule` stores minimum/maximum coverage by brand, process and weekday. `OperatingCalendar` and `PublicHoliday` describe client operating dates separately from employee schedules. Employee availability, weekly offs and leave/comp-off are represented separately because they have different recurrence and approval semantics. `Roster`, `RosterAssignment` and `RosterConflict` represent a monthly plan, its shifts and validation findings.

## 2. Roster generation and constraints

The operations manager supplies a date range and default shift. The deterministic scheduler iterates configured brand/process/day requirements, finds explicitly allocated employees and filters them by employment dates, date-specific or recurring availability, weekly offs, approved leave/comp-off, brand operating calendar, process rules, overlapping shifts and weekly work limits. Remaining candidates are ranked by existing weekly hours, workdays and employee ID. The scheduler assigns until the minimum staffing requirement is met or no eligible employee remains. Unfilled requirements become coverage-gap findings rather than silent omissions.

The algorithm is a transparent greedy heuristic; it is not a globally optimal constraint solver. Hard constraints take precedence over preferences. Publishing is blocked when open validation errors remain.

## 3. Single-resource and multi-resource brands

A single-resource brand may allocate one dedicated employee to several processes; the same employee can cover those process responsibilities in a shared shift where the configured rules permit it. Multi-resource brands can assign separate employees to different processes or multiple employees to the same process. Minimum and maximum coverage are configured per brand/process/weekday rather than assumed globally.

## 4. What happens when a dedicated employee becomes unavailable?

The assessment demonstration uses employee `SMP001`, the dedicated resource for Sample D2C Brand 01. A one-day draft roster is generated for January 4, 2027. After generation, a date-specific unavailability record is added for that employee and the roster is revalidated. The local PostgreSQL run checked 101 assignments and reported four assignment-level availability conflicts plus four resulting coverage gaps (CS, ACC, NDR and Retention), for eight open conflicts total. The validator returned `publish_ready: false`, so the invalid draft cannot be published. The demonstration roster is intentionally retained as draft evidence.

## 5. Conflicting requirements and insufficient staffing

Mandatory constraints such as active allocation, employment dates, availability, weekly offs, approved leave/comp-off, operating hours, shift overlap and weekly limits prevent an assignment. Coverage rules express the minimum staffing needed for a brand/process/date. If no eligible employee can meet that minimum, the system records a coverage gap. Conflict records can be reviewed and resolved by an operations manager, but a conflict should only be marked resolved after the underlying staffing or schedule issue has actually been corrected and the roster has been revalidated.

## 6. Automation and human control

The system automates candidate selection, schedule generation, availability/overlap/capacity checks, coverage validation, conflict creation, schedule views and CSV export. Human operators remain responsible for maintaining allocations and rules, reviewing conflicts, making manual changes, approving leave and deciding when a valid roster should be published. This prevents incomplete schedules from being silently treated as final.

## 7. Scaling to twice the team and brand count

The relational model can accommodate additional records without changing the application structure. For larger deployments, I would add indexes around date and assignment lookups, paginate schedule endpoints, move generation into a background job with progress reporting, improve query batching, and evaluate a constraint solver if the scheduling rules become too complex for a greedy heuristic. Authentication, role-based access, audit history, monitoring and backups would also be required before production use.

## 8. What I would improve with one additional week

I would prioritise automated scheduling regression tests, a manual replace/reassign workflow with a preview of downstream coverage impact, employee/pod-lead approval roles and stronger query performance for large rosters. After that, I would improve fairness of weekly-off distribution and compare alternative roster plans.
