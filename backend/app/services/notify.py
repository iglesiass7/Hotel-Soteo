"""Reglas de destinatarios (spec 4.4.1). Se calculan SIEMPRE en el backend."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Notification, RoomRequest, StaffUser

FLOOR_ROLES = {"housekeeping", "room_service", "maintenance"}
TEAM_FOR_TYPE = {
    "food": "kitchen",
    "food_delivery": "room_service",
    "towels": "housekeeping",
    "housekeeping": "housekeeping",
    "maintenance": "maintenance",
}


def covers_floor(user: StaffUser, floor_id: int | None) -> bool:
    if user.role not in FLOOR_ROLES:
        return True
    if floor_id is None:
        return False
    return user.all_floors or floor_id in (user.floor_ids_json or [])


def is_supervisor_of(user: StaffUser, team: str) -> bool:
    return user.role == "admin" or team in (user.supervised_teams_json or [])


def can_see_request(user: StaffUser, req: RoomRequest) -> bool:
    if is_supervisor_of(user, req.team):
        return True
    if req.scope == "global" and req.team == "all":
        return user.active
    return user.team == req.team and covers_floor(user, req.floor_id)


def team_members(db: Session, team: str, floor_id: int | None) -> list[StaffUser]:
    users = db.scalars(select(StaffUser).where(StaffUser.active.is_(True))).all()
    if team == "all":
        return list(users)
    return [u for u in users if u.team == team and covers_floor(u, floor_id)]


def supervisors(db: Session, team: str) -> list[StaffUser]:
    users = db.scalars(select(StaffUser).where(StaffUser.active.is_(True))).all()
    return [u for u in users if team in (u.supervised_teams_json or [])]


def _create(db: Session, users: list[StaffUser], type_: str, resource: str, priority: str) -> int:
    n = 0
    for u in users:
        if not u.notifications_enabled:
            continue
        db.add(Notification(recipient_user_id=u.id, type=type_, resource=resource, priority=priority))
        n += 1
    db.flush()
    return n


def notify_team(db: Session, team: str, floor_id: int | None, type_: str, resource: str, priority: str = "normal") -> int:
    return _create(db, team_members(db, team, floor_id), type_, resource, priority)


def notify_users(db: Session, users: list[StaffUser], type_: str, resource: str, priority: str = "normal") -> int:
    return _create(db, users, type_, resource, priority)


def notify_supervisors(db: Session, team: str, type_: str, resource: str, priority: str = "normal") -> int:
    return _create(db, supervisors(db, team), type_, resource, priority)


def notify_reception(db: Session, type_: str, resource: str, priority: str = "normal") -> int:
    """La alerta lleva solo tipo y referencia: nunca documento, descripción ni código."""
    return notify_team(db, "reception", None, type_, resource, priority)
