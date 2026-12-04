from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routers.health import router as health_router
from app.routers.employees import router as employees_router
from app.routers.brand import router as brand_router
from app.routers.process import router as process_router
from app.routers.pod import router as pod_router
from app.routers.availability import router as availability_router
from app.routers.weekly_off import router as weekly_off_router
from app.routers.leave import router as leave_router
from app.routers.operating_calendar import router as operating_calendar_router
from app.routers.public_holidays import router as public_holidays_router
from app.routers.staffing_rule import router as staffing_rule_router
from app.routers.allocations import router as allocations_router
from app.routers.roster import router as roster_router
from app.routers.roster_assignment import router as roster_assignment_router
from app.routers.roster_workflow import router as roster_workflow_router
from app.routers.dashboard import router as dashboard_router

app = FastAPI(
    title=settings.app_name,
    description="Monthly roster planning, deterministic scheduling, validation and reporting API.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    health_router,
    employees_router,
    brand_router,
    process_router,
    pod_router,
    availability_router,
    weekly_off_router,
    leave_router,
    operating_calendar_router,
    public_holidays_router,
    staffing_rule_router,
    allocations_router,
    roster_router,
    roster_assignment_router,
    roster_workflow_router,
    dashboard_router,
):
    app.include_router(router)


@app.get("/")
def root():
    return {
        "message": "Smart Roster Management System API is running",
        "docs": "/docs",
        "health": "/health",
    }
