"""Administración (contenido, menú, oferta de traslado y combis) + vistas de traslado para recepción/combi."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.timeutil import now_utc
from ..models import HotelContent, MenuItem, StaffUser, TransferRequest, TransferRun
from .. import schemas as S
from ..services import transfers as T
from .deps import panel_call, require_roles

router = APIRouter(tags=["administración y traslados"])
admin_user = require_roles("admin")
transfer_viewer = require_roles("reception", "transport")


# ---------------------------------------------------------------- contenido del hotel
# (la ruta de traslado va primero: si no, la genérica {slug} la captura)
@router.put("/v1/admin/services/transfer/date-overrides/{on}")
def transfer_override(on: date, body: S.DateOverrideIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.set_date_override, db, user, on, body.direction, body.enabled, body.windows, body.reason)


@router.put("/v1/admin/services/{slug}/date-overrides/{on}")
def service_override(slug: str, on: date, body: S.ServiceOverrideIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    row = db.scalar(select(HotelContent).where(HotelContent.slug == slug, HotelContent.kind == "service"))
    if not row or slug == "transfer":
        raise HTTPException(404, "Servicio inexistente (para traslado usar /v1/admin/services/transfer/date-overrides)")
    d = dict(row.details_json)
    d["date_overrides"] = {**(d.get("date_overrides") or {}),
                           on.isoformat(): {"closed": body.closed, "reason": body.reason, "hours": body.hours, "by": user.username}}
    row.details_json, row.reviewed_at = d, now_utc()
    db.commit()
    return {"service": slug, "date": on.isoformat(), **d["date_overrides"][on.isoformat()]}


@router.patch("/v1/admin/menu/{item_id}")
def patch_menu(item_id: int, body: S.MenuItemPatch, user: StaffUser = Depends(require_roles("kitchen")), db: Session = Depends(get_db)):
    m = db.get(MenuItem, item_id)
    if not m:
        raise HTTPException(404)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(m, k, v)
    db.commit()
    return {"id": m.id, "name": m.name, "price_cents": m.price_cents, "stock_qty": m.stock_qty, "available": m.available}


@router.get("/v1/staff/menu")
def list_menu(user: StaffUser = Depends(require_roles("kitchen", "reception", "room_service")), db: Session = Depends(get_db)):
    return [{"id": m.id, "name": m.name, "category": m.category, "price_cents": m.price_cents, "stock_qty": m.stock_qty,
             "available": m.available, "description": m.description, "ingredients": m.ingredients,
             "allergens": m.allergens_json, "allergens_verified": m.allergens_verified,
             "sale_from": m.sale_from, "sale_until": m.sale_until}
            for m in db.scalars(select(MenuItem).order_by(MenuItem.category, MenuItem.name)).all()]


# ---------------------------------------------------------------- traslado: oferta y combis
@router.get("/v1/staff/transfers/requests")
def transfer_requests(user: StaffUser = Depends(transfer_viewer), db: Session = Depends(get_db)):
    return [T.request_view(r) for r in db.scalars(select(TransferRequest).order_by(TransferRequest.service_date)).all()]


@router.get("/v1/staff/transfers/runs")
def transfer_runs(user: StaffUser = Depends(transfer_viewer), db: Session = Depends(get_db)):
    q = select(TransferRun).order_by(TransferRun.departure_at)
    if user.role == "transport":
        q = q.where(TransferRun.driver_user_id == user.id, TransferRun.status.in_(("confirmed", "en_route", "completed")))
    return {"offer": T.cfg(db), "runs": [T.run_view(db, r) for r in db.scalars(q).all()]}


@router.post("/v1/staff/transfers/runs/{run_id}/mark")
def driver_mark(run_id: int, body: S.DriverMarkIn, user: StaffUser = Depends(require_roles("transport")), db: Session = Depends(get_db)):
    return panel_call(T.driver_mark, db, user, run_id, body.status)


@router.post("/v1/admin/transfers/refresh-flights")
def refresh_flights(user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.refresh_flights, db)


@router.post("/v1/admin/transfers/propose-runs")
def propose(body: S.ProposeRunsIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    runs = panel_call(T.propose_runs, db, body.service_date, body.direction)
    return [T.run_view(db, r) for r in runs]


@router.post("/v1/admin/transfers/runs/{run_id}/confirm")
def confirm(run_id: int, body: S.ConfirmRunIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.confirm_run, db, run_id, body.vehicle, body.driver, body.departure_local, body.driver_user_id)


@router.post("/v1/admin/transfers/runs/{run_id}/reschedule")
def reschedule(run_id: int, body: S.RescheduleIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.reschedule_run, db, run_id, body.new_departure_local)


@router.post("/v1/admin/transfers/runs/{run_id}/keep")
def keep(run_id: int, body: S.KeepScheduleIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.keep_schedule, db, run_id, body.notify)


@router.post("/v1/admin/transfers/requests/{req_id}/move")
def move(req_id: int, body: S.MoveIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.move_request, db, req_id, body.target_run_id)


@router.post("/v1/admin/transfers/requests/{req_id}/cancel")
def cancel_transfer(req_id: int, body: S.CancelTransferIn, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    return panel_call(T.cancel_request, db, req_id, body.reason)
