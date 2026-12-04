from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.employee import Employee
from app.models.process import Process
from app.models.brand import Brand
from app.models.pod import Pod
from app.models.associations import employee_pods, employee_processes, brand_processes, pod_brand_processes, employee_brand_processes
from app.schemas.allocations import EmployeeProcessLink, EmployeePodLink, BrandProcessLink, PodBrandProcessLink, EmployeeBrandProcessLink

router = APIRouter(prefix="/allocations", tags=["Resource Allocations"])


def _require_active(model, entity_id: int, label: str, db: Session):
    obj = db.get(model, entity_id)
    if obj is None or not getattr(obj, "is_active", True):
        raise HTTPException(404, f"Active {label} not found.")
    return obj


@router.post("/employee-processes", status_code=status.HTTP_201_CREATED)
def link_employee_process(data: EmployeeProcessLink, db: Session = Depends(get_db)):
    _require_active(Employee, data.employee_id, "employee", db)
    _require_active(Process, data.process_id, "process", db)
    exists = db.execute(select(employee_processes).where(
        employee_processes.c.employee_id == data.employee_id,
        employee_processes.c.process_id == data.process_id,
    )).first()
    if not exists:
        db.execute(employee_processes.insert().values(**data.model_dump()))
        db.commit()
    return {"message": "Employee-process allocation saved.", **data.model_dump()}


@router.get("/employee-processes")
def list_employee_processes(employee_id: int | None = None, process_id: int | None = None, db: Session = Depends(get_db)):
    query = select(employee_processes)
    if employee_id is not None:
        query = query.where(employee_processes.c.employee_id == employee_id)
    if process_id is not None:
        query = query.where(employee_processes.c.process_id == process_id)
    return [dict(row._mapping) for row in db.execute(query).all()]


@router.delete("/employee-processes/{employee_id}/{process_id}")
def unlink_employee_process(employee_id: int, process_id: int, db: Session = Depends(get_db)):
    result = db.execute(delete(employee_processes).where(
        employee_processes.c.employee_id == employee_id,
        employee_processes.c.process_id == process_id,
    ))
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Employee-process allocation not found.")
    return {"message": "Employee-process allocation removed."}


@router.post("/employee-pods", status_code=status.HTTP_201_CREATED)
def link_employee_pod(data: EmployeePodLink, db: Session = Depends(get_db)):
    _require_active(Employee, data.employee_id, "employee", db)
    _require_active(Pod, data.pod_id, "pod", db)
    row = db.execute(select(employee_pods).where(
        employee_pods.c.employee_id == data.employee_id,
        employee_pods.c.pod_id == data.pod_id,
    )).first()
    if row:
        db.execute(employee_pods.update().where(
            employee_pods.c.employee_id == data.employee_id,
            employee_pods.c.pod_id == data.pod_id,
        ).values(is_active=data.is_active))
    else:
        db.execute(employee_pods.insert().values(**data.model_dump()))
    db.commit()
    return {"message": "Employee-pod allocation saved.", **data.model_dump()}


@router.get("/employee-pods")
def list_employee_pods(employee_id: int | None = None, pod_id: int | None = None, db: Session = Depends(get_db)):
    query = select(employee_pods)
    if employee_id is not None:
        query = query.where(employee_pods.c.employee_id == employee_id)
    if pod_id is not None:
        query = query.where(employee_pods.c.pod_id == pod_id)
    return [dict(row._mapping) for row in db.execute(query).all()]


@router.delete("/employee-pods/{employee_id}/{pod_id}")
def unlink_employee_pod(employee_id: int, pod_id: int, db: Session = Depends(get_db)):
    result = db.execute(delete(employee_pods).where(
        employee_pods.c.employee_id == employee_id,
        employee_pods.c.pod_id == pod_id,
    ))
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Employee-pod allocation not found.")
    return {"message": "Employee-pod allocation removed."}


@router.post("/brand-processes", status_code=status.HTTP_201_CREATED)
def link_brand_process(data: BrandProcessLink, db: Session = Depends(get_db)):
    _require_active(Brand, data.brand_id, "brand", db)
    _require_active(Process, data.process_id, "process", db)
    row = db.execute(select(brand_processes).where(
        brand_processes.c.brand_id == data.brand_id,
        brand_processes.c.process_id == data.process_id,
    )).first()
    if not row:
        db.execute(brand_processes.insert().values(**data.model_dump()))
        db.commit()
    return {"message": "Brand-process allocation saved.", **data.model_dump()}


@router.get("/brand-processes")
def list_brand_processes(brand_id: int | None = None, process_id: int | None = None, db: Session = Depends(get_db)):
    query = select(brand_processes)
    if brand_id is not None:
        query = query.where(brand_processes.c.brand_id == brand_id)
    if process_id is not None:
        query = query.where(brand_processes.c.process_id == process_id)
    return [dict(row._mapping) for row in db.execute(query).all()]


@router.delete("/brand-processes/{brand_id}/{process_id}")
def unlink_brand_process(brand_id: int, process_id: int, db: Session = Depends(get_db)):
    result = db.execute(delete(brand_processes).where(
        brand_processes.c.brand_id == brand_id,
        brand_processes.c.process_id == process_id,
    ))
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Brand-process allocation not found.")
    return {"message": "Brand-process allocation removed."}


@router.post("/pod-brand-processes", status_code=status.HTTP_201_CREATED)
def link_pod_brand_process(data: PodBrandProcessLink, db: Session = Depends(get_db)):
    _require_active(Pod, data.pod_id, "pod", db)
    _require_active(Brand, data.brand_id, "brand", db)
    _require_active(Process, data.process_id, "process", db)
    brand_process = db.execute(select(brand_processes).where(
        brand_processes.c.brand_id == data.brand_id,
        brand_processes.c.process_id == data.process_id,
    )).first()
    if not brand_process:
        raise HTTPException(400, "Create the brand-process allocation first.")
    row = db.execute(select(pod_brand_processes).where(
        pod_brand_processes.c.pod_id == data.pod_id,
        pod_brand_processes.c.brand_id == data.brand_id,
        pod_brand_processes.c.process_id == data.process_id,
    )).first()
    if not row:
        db.execute(pod_brand_processes.insert().values(**data.model_dump()))
        db.commit()
    return {"message": "Pod-brand-process allocation saved.", **data.model_dump()}


@router.get("/pod-brand-processes")
def list_pod_brand_processes(pod_id: int | None = None, brand_id: int | None = None, process_id: int | None = None, db: Session = Depends(get_db)):
    query = select(pod_brand_processes)
    if pod_id is not None:
        query = query.where(pod_brand_processes.c.pod_id == pod_id)
    if brand_id is not None:
        query = query.where(pod_brand_processes.c.brand_id == brand_id)
    if process_id is not None:
        query = query.where(pod_brand_processes.c.process_id == process_id)
    return [dict(row._mapping) for row in db.execute(query).all()]


@router.delete("/pod-brand-processes/{pod_id}/{brand_id}/{process_id}")
def unlink_pod_brand_process(pod_id: int, brand_id: int, process_id: int, db: Session = Depends(get_db)):
    result = db.execute(delete(pod_brand_processes).where(
        pod_brand_processes.c.pod_id == pod_id,
        pod_brand_processes.c.brand_id == brand_id,
        pod_brand_processes.c.process_id == process_id,
    ))
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Pod-brand-process allocation not found.")
    return {"message": "Pod-brand-process allocation removed."}


@router.post("/employee-brand-processes", status_code=status.HTTP_201_CREATED)
def link_employee_brand_process(data: EmployeeBrandProcessLink, db: Session = Depends(get_db)):
    _require_active(Employee, data.employee_id, "employee", db)
    _require_active(Brand, data.brand_id, "brand", db)
    _require_active(Process, data.process_id, "process", db)
    bp = db.execute(select(brand_processes).where(
        brand_processes.c.brand_id == data.brand_id,
        brand_processes.c.process_id == data.process_id,
    )).first()
    if not bp:
        raise HTTPException(400, "Create the brand-process allocation first.")
    ep = db.execute(select(employee_processes).where(
        employee_processes.c.employee_id == data.employee_id,
        employee_processes.c.process_id == data.process_id,
    )).first()
    if not ep:
        raise HTTPException(400, "Create the employee-process skill allocation first.")
    row = db.execute(select(employee_brand_processes).where(
        employee_brand_processes.c.employee_id == data.employee_id,
        employee_brand_processes.c.brand_id == data.brand_id,
        employee_brand_processes.c.process_id == data.process_id,
    )).first()
    if row:
        db.execute(employee_brand_processes.update().where(
            employee_brand_processes.c.employee_id == data.employee_id,
            employee_brand_processes.c.brand_id == data.brand_id,
            employee_brand_processes.c.process_id == data.process_id,
        ).values(is_active=data.is_active))
    else:
        db.execute(employee_brand_processes.insert().values(**data.model_dump()))
    db.commit()
    return {"message": "Employee-brand-process allocation saved.", **data.model_dump()}


@router.get("/employee-brand-processes")
def list_employee_brand_processes(employee_id: int | None = None, brand_id: int | None = None, process_id: int | None = None, db: Session = Depends(get_db)):
    query = select(employee_brand_processes)
    if employee_id is not None:
        query = query.where(employee_brand_processes.c.employee_id == employee_id)
    if brand_id is not None:
        query = query.where(employee_brand_processes.c.brand_id == brand_id)
    if process_id is not None:
        query = query.where(employee_brand_processes.c.process_id == process_id)
    return [dict(row._mapping) for row in db.execute(query).all()]


@router.delete("/employee-brand-processes/{employee_id}/{brand_id}/{process_id}")
def unlink_employee_brand_process(employee_id: int, brand_id: int, process_id: int, db: Session = Depends(get_db)):
    result = db.execute(delete(employee_brand_processes).where(
        employee_brand_processes.c.employee_id == employee_id,
        employee_brand_processes.c.brand_id == brand_id,
        employee_brand_processes.c.process_id == process_id,
    ))
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Employee-brand-process allocation not found.")
    return {"message": "Employee-brand-process allocation removed."}
