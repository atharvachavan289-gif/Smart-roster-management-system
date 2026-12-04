# Assessment Requirements and Evidence Matrix

| Assessment requirement | Implementation area | Demonstration/evidence |
|---|---|---|
| Manage employees, brands, processes, pods and pod leads | Master-data APIs and React management pages | Dashboard and People & Pods / Brands & Allocations pages; local dashboard showed 33 active employees, 25 brands, 4 processes and 5 pods |
| Model dedicated and multi-resource brands | Direct employee/brand/process allocation | Seed data models 25 brands; 20 of 25 (80%) are intended as single-resource brands, with the rest having multiple resources |
| Configure availability, weekly offs, planned leave and comp-offs | Availability, weekly-off and leave APIs/models | Seed data includes sample unavailability, weekly offs, approved leave and comp-off scenarios |
| Support public holidays and client-specific operating rules | Public Holidays, Operating Calendar and Staffing Rules | Configurable rules by brand/process/day; sample 365-day process behavior |
| Generate a monthly roster | `POST /rosters/generate` | December 2026 local run created 2,230 assignments |
| Detect coverage gaps and constraint violations | Roster validation and conflict records | December 2026 revalidation returned zero open conflicts; publish succeeded |
| Handle an employee becoming unavailable after generation | Date-specific availability plus revalidation | January 4, 2027 local demo: 4 assignment issues, 4 coverage gaps, 8 open conflicts, publish-ready false |
| Provide company, pod, brand, process and employee views | Five schedule-view endpoints and frontend Schedule views | User opened the schedule views and exported the roster CSV to Excel |
| Support manual roster changes and validation | Roster assignment create/update/delete APIs | Existing assignment CRUD endpoints have been exercised; revalidate after changes |
| Export rosters | CSV export endpoint | User downloaded and opened the CSV in Excel |
| Block publishing when validation errors remain | Publish endpoint | January change demo returned `publish_ready: false`; December clean roster was published |

## Scope notes

- Public deployment, production authentication/authorization and production-grade security remain deployment work, not completed evidence.
- The scheduler is deterministic and greedy, not a globally optimal constraint solver.
- The January change-handling roster is deliberately left in draft and should remain so for the demo.
