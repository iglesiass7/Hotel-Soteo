"""Recepción: «Hoy», reservas, check-in/out, objetos encontrados, reclamos, retiros, leads, traslados (solo lectura)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..models import Booking, EmailDelivery, Lead, StaffUser
from .. import schemas as S
from ..services import booking as booking_svc, lost_items, reception as rec
from .deps import panel_call, require_roles

router = APIRouter(prefix="/v1/reception", tags=["recepción"])
reception_user = require_roles("reception")


@router.get("/today")
def today(date_: date | None = None, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return rec.today_board(db, date_)


@router.get("/bookings")
def bookings(q: str | None = None, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return [rec.booking_view(b) for b in booking_svc.search_bookings(db, q)]


@router.get("/bookings/{booking_id}")
def booking_detail(booking_id: int, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    b = db.get(Booking, booking_id)
    if not b:
        raise HTTPException(404)
    emails = db.scalars(select(EmailDelivery).where(EmailDelivery.booking_id == b.id).order_by(EmailDelivery.id)).all()
    return {**rec.booking_view(b, full=True),
            "emails": [{"kind": e.kind, "status": e.status, "sent_at": e.sent_at.isoformat() if e.sent_at else None,
                        "error": e.error} for e in emails]}


@router.post("/bookings/{booking_id}/check-in")
def check_in(booking_id: int, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return panel_call(rec.check_in, db, user, booking_id)


@router.post("/bookings/{booking_id}/check-out")
def check_out(booking_id: int, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return panel_call(rec.check_out, db, user, booking_id)


@router.get("/found-items")
def found_items(user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return rec.found_items_view(db)


@router.post("/found-items")
def register_found_item(body: S.FoundItemIn, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return panel_call(lost_items.register_found_item, db, user, **body.model_dump())


@router.get("/lost-items")
def lost_cases(user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return rec.lost_cases_view(db)


@router.get("/lost-items/{case_id}")
def lost_case(case_id: int, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return panel_call(rec.lost_case_detail, db, case_id)


@router.post("/lost-items/{case_id}/verify-and-issue-code")
def verify_and_issue(case_id: int, body: S.ManualIssueIn, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return panel_call(lost_items.manual_verify_and_issue, db, user, case_id, body.found_item_id, body.identity_checked,
                      body.note)


@router.get("/pickups")
def pickups(user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return rec.today_board(db, None)["pending_pickups"]


@router.post("/pickups/redeem")
def redeem(body: S.RedeemIn, user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return panel_call(lost_items.redeem_pickup, db, user, body.case_id, body.code, body.receiver_name, body.identity_checked)


@router.get("/leads")
def leads(user: StaffUser = Depends(reception_user), db: Session = Depends(get_db)):
    return [{"id": l.id, "need": l.need, "reason": l.reason, "budget": l.budget, "contact": l.contact, "consent": l.consent,
             "source": l.source, "status": l.status, "booking_id": l.booking_id, "created_at": l.created_at.isoformat()}
            for l in db.scalars(select(Lead).order_by(Lead.id.desc())).all()]
