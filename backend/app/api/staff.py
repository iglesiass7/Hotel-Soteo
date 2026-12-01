"""Panel del personal: sesión, preferencias, tareas, notificaciones (SSE + polling)."""
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.db import SessionLocal, get_db
from ..core.security import verify_password
from ..core.timeutil import now_utc
from ..models import Floor, Notification, RoomRequest, StaffUser
from .. import schemas as S
from ..services import notify as N, room_requests as rr
from .deps import SESSION_COOKIE, current_user, make_session_cookie, panel_call

router = APIRouter(prefix="/v1/staff", tags=["personal"])


def me_view(u: StaffUser) -> dict:
    return {"id": u.id, "username": u.username, "name": u.name, "role": u.role, "team": u.team,
            "notifications_enabled": u.notifications_enabled, "all_floors": u.all_floors, "floor_ids": u.floor_ids_json,
            "uses_floor_selector": u.role in N.FLOOR_ROLES, "supervised_teams": u.supervised_teams_json}


@router.post("/login")
def login(body: S.LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(StaffUser).where(StaffUser.username == body.username))
    if not user or not user.active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Usuario o contraseña inválidos")
    response.set_cookie(SESSION_COOKIE, make_session_cookie(user.id), httponly=True, samesite="lax",
                        secure=settings.cookie_secure, max_age=60 * 60 * 12)
    return me_view(user)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user: StaffUser = Depends(current_user)):
    return {**me_view(user), "modes": {"email": settings.email_mode, "flights": settings.flights_mode}}


@router.get("/floors")
def floors(user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    """Pisos del hotel para el selector de cobertura (solo lectura)."""
    return [{"id": f.id, "number": f.number, "label": f.label} for f in db.scalars(select(Floor).order_by(Floor.number)).all()]


@router.put("/me/floor-coverage")
def floor_coverage(body: S.FloorCoverageIn, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    if user.role not in N.FLOOR_ROLES:
        raise HTTPException(status_code=403, detail="Tu rol no usa selector de pisos")
    valid = {f.id for f in db.scalars(select(Floor)).all()}
    if any(f not in valid for f in body.floor_ids):
        raise HTTPException(status_code=422, detail="Piso inexistente")
    new_floors = set(body.floor_ids)
    if not body.all_floors:
        active = db.scalars(select(RoomRequest).where(RoomRequest.assigned_to == user.id, RoomRequest.status == "in_progress")).all()
        stranded = [r.reference for r in active if r.floor_id not in new_floors]
        if stranded:
            raise HTTPException(status_code=409, detail={"error_code": "active_tasks_on_removed_floor",
                                                         "message": "Finalizá o devolvé estas tareas antes de quitar el piso", "tasks": stranded})
    user.all_floors, user.floor_ids_json = body.all_floors, [] if body.all_floors else sorted(new_floors)
    db.commit()
    return me_view(user)


@router.patch("/me/notification-preferences")
def notification_prefs(body: S.NotificationPrefsIn, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    user.notifications_enabled = body.notifications_enabled
    if body.notifications_enabled:
        # Al reactivar no suenan avisos viejos: se marcan como leídos.
        for n in db.scalars(select(Notification).where(Notification.recipient_user_id == user.id, Notification.read_at.is_(None))).all():
            n.read_at = now_utc()
    db.commit()
    return me_view(user)


@router.get("/room-requests")
def list_requests(include_closed: bool = False, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return [rr.staff_view(db, r) for r in rr.staff_visible(db, user, include_closed)]


@router.post("/room-requests/{req_id}/claim")
def claim(req_id: int, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.claim, db, user, req_id))


@router.post("/room-requests/{req_id}/release")
def release(req_id: int, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.release, db, user, req_id))


@router.post("/room-requests/{req_id}/complete")
def complete(req_id: int, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.complete, db, user, req_id))


@router.post("/room-requests/{req_id}/resolve-change")
def resolve_change(req_id: int, body: S.ResolveChangeIn, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.resolve_change, db, user, req_id, body.accept, body.reason))


@router.post("/room-requests/{req_id}/eta")
def set_eta(req_id: int, body: S.EtaIn, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.set_eta, db, user, req_id, body.minutes))


@router.post("/room-requests/{req_id}/priority")
def set_priority(req_id: int, body: S.PriorityIn, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.set_priority, db, user, req_id, body.priority, body.reason))


@router.post("/global-tasks")
def global_task(body: S.GlobalTaskIn, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    return rr.staff_view(db, panel_call(rr.create_global_task, db, user, body.description, body.priority))


@router.get("/notifications")
def list_notifications(unread_only: bool = True, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    """Polling de respaldo. Ignora la preferencia para la LISTA de tareas, pero los avisos solo existen si estaban activos."""
    q = select(Notification).where(Notification.recipient_user_id == user.id)
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    return [{"id": n.id, "type": n.type, "resource": n.resource, "priority": n.priority, "created_at": n.created_at.isoformat()}
            for n in db.scalars(q.order_by(Notification.id.desc()).limit(100)).all()]


@router.post("/notifications/{notif_id}/read")
def mark_read(notif_id: int, user: StaffUser = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notif_id)
    if n and n.recipient_user_id == user.id:
        n.read_at = now_utc()
        db.commit()
    return {"ok": True}


def _stream_start(request: Request) -> tuple[int, int]:
    with SessionLocal() as db:
        user_id = current_user(request, db).id
        last = db.scalar(select(Notification.id).where(Notification.recipient_user_id == user_id)
                         .order_by(Notification.id.desc()).limit(1)) or 0
    return user_id, last


def _stream_poll(user_id: int, last: int) -> tuple[bool, list[dict]]:
    with SessionLocal() as db:
        u = db.get(StaffUser, user_id)
        if not u or not u.notifications_enabled:
            return False, []
        return True, [{"id": n.id, "type": n.type, "resource": n.resource, "priority": n.priority}
                      for n in db.scalars(select(Notification).where(Notification.recipient_user_id == user_id,
                                                                     Notification.id > last).order_by(Notification.id)).all()]


@router.get("/notifications/stream", response_class=EventSourceResponse)
async def stream(request: Request):
    """SSE: entrega avisos nuevos. Re-chequea la preferencia antes de cada evento.

    Dos reglas para no trabar SQLite:
    1. No usa Depends(get_db): cada vuelta abre y CIERRA su sesión antes de enviar.
    2. Las consultas corren en un hilo (asyncio.to_thread). Si corrieran en el bucle de eventos y tuvieran que
       esperar un bloqueo, congelarían el servidor entero, incluida la request que tiene que liberarlo.
    """
    user_id, last = await asyncio.to_thread(_stream_start, request)
    while True:
        if await request.is_disconnected():
            break
        enabled, new = await asyncio.to_thread(_stream_poll, user_id, last)
        if not enabled:
            break  # al apagar avisos, el backend deja de entregar eventos
        for n in new:
            last = n["id"]
            yield ServerSentEvent(data=n, event="notification", id=str(n["id"]))
        await asyncio.sleep(2)
