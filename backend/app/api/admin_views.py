"""Vistas de solo lectura para el panel (S23 servicios, S24 habitaciones, S25 personal, S28 correos).

Solo arman la respuesta: no deciden nada de negocio. La única escritura es activar/desactivar
una cuenta del personal (S25), que valida que el admin no se desactive a sí mismo.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..models import Booking, EmailDelivery, Floor, HotelContent, Room, StaffUser
from ..core.timeutil import fmt_ars
from ..services.hotel_info import beds_view
from .deps import require_roles

router = APIRouter(tags=["administración (vistas del panel)"])
admin_user = require_roles("admin")


@router.get("/v1/admin/services")
def services(user: StaffUser = Depends(require_roles("admin", "reception")), db: Session = Depends(get_db)):
    rows = db.scalars(select(HotelContent).where(HotelContent.kind.in_(("service", "system"))).order_by(HotelContent.id)).all()
    return [{"slug": r.slug, "title": r.title, "kind": r.kind, "details": r.details_json,
             "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None} for r in rows]


@router.get("/v1/admin/rooms")
def rooms(user: StaffUser = Depends(require_roles("admin", "reception")), db: Session = Depends(get_db)):
    occupied = {b.room_id: b.guest_name for b in db.scalars(select(Booking).where(Booking.stay_status == "checked_in")).all()}
    out = []
    for f in db.scalars(select(Floor).order_by(Floor.number)).all():
        rs = db.scalars(select(Room).where(Room.floor_id == f.id).order_by(Room.number)).all()
        out.append({"id": f.id, "number": f.number, "label": f.label, "rooms": [
            {"id": r.id, "number": r.number, "type": r.room_type.name, "capacity": r.room_type.capacity,
             "rate_text": fmt_ars(r.room_type.nightly_rate_cents), "beds": beds_view(r.room_type)["options"],
             "status": "inactiva" if not r.active else ("ocupada" if r.id in occupied else "libre"),
             "guest": occupied.get(r.id)} for r in rs]})
    return out


def staff_row(u: StaffUser) -> dict:
    return {"id": u.id, "username": u.username, "name": u.name, "role": u.role, "team": u.team, "active": u.active,
            "all_floors": u.all_floors, "floor_ids": u.floor_ids_json, "supervised_teams": u.supervised_teams_json,
            "notifications_enabled": u.notifications_enabled}


@router.get("/v1/admin/staff")
def staff(role: str | None = None, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    q = select(StaffUser).order_by(StaffUser.role, StaffUser.name)
    if role:
        q = q.where(StaffUser.role == role)
    return [staff_row(u) for u in db.scalars(q).all()]


class StaffPatch(BaseModel):
    active: bool


@router.patch("/v1/admin/staff/{user_id}")
def patch_staff(user_id: int, body: StaffPatch, user: StaffUser = Depends(admin_user), db: Session = Depends(get_db)):
    target = db.get(StaffUser, user_id)
    if not target:
        raise HTTPException(404)
    if target.id == user.id and not body.active:
        raise HTTPException(409, detail={"error_code": "cannot_disable_self",
                                         "message": "No podés desactivar tu propia cuenta."})
    target.active = body.active
    db.commit()
    return staff_row(target)


@router.get("/v1/admin/emails")
def emails(user: StaffUser = Depends(require_roles("reception")), db: Session = Depends(get_db)):
    rows = db.scalars(select(EmailDelivery).order_by(EmailDelivery.id.desc()).limit(200)).all()
    out = []
    for e in rows:
        b = db.get(Booking, e.booking_id) if e.booking_id else None
        out.append({"id": e.id, "kind": e.kind, "recipient": e.recipient, "subject": e.subject, "status": e.status,
                    "error": e.error, "sent_at": e.sent_at.isoformat() if e.sent_at else None,
                    "created_at": e.created_at.isoformat(), "booking_reference": b.reference if b else None,
                    "case_id": e.lost_item_case_id, "transfer_request_id": e.transfer_request_id})
    return out
