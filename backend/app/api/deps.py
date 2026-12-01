"""Autenticación: secreto de servicio para ElevenLabs y cookie de sesión para el panel."""
import hmac
from typing import Callable

from fastapi import Depends, Header, HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.db import get_db
from ..core.responses import ServiceError, fail, ok
from ..models import StaffUser

SESSION_COOKIE = "soteo_session"
_session = URLSafeTimedSerializer(settings.signing_secret, salt="staff-session")


def require_agent_secret(x_agent_secret: str = Header(default="", alias="X-Agent-Secret")):
    if not hmac.compare_digest(x_agent_secret, settings.agent_secret):
        raise HTTPException(status_code=401, detail="invalid agent secret")


def make_session_cookie(user_id: int) -> str:
    return _session.dumps({"u": user_id})


def current_user(request: Request, db: Session = Depends(get_db)) -> StaffUser:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="login required")
    try:
        data = _session.loads(token, max_age=60 * 60 * 12)
    except BadSignature:
        raise HTTPException(status_code=401, detail="invalid session")
    user = db.get(StaffUser, data["u"])
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="inactive user")
    return user


def require_roles(*roles: str) -> Callable:
    def dep(user: StaffUser = Depends(current_user)) -> StaffUser:
        if user.role not in roles and user.role != "admin":
            raise HTTPException(status_code=403, detail="forbidden for role")
        return user
    return dep


def agent_call(fn: Callable, *args, **kwargs) -> dict:
    """Ejecuta un servicio y lo envuelve en {status, data, message_for_agent, error_code}."""
    try:
        data = fn(*args, **kwargs)
    except ServiceError as e:
        return fail(e.error_code, e.message, e.data)
    data = dict(data or {})
    message = data.pop("_message", "")
    return ok(data, message)


def panel_call(fn: Callable, *args, **kwargs):
    """Para el panel: los errores de negocio salen como HTTP con código tipado."""
    try:
        return fn(*args, **kwargs)
    except ServiceError as e:
        raise HTTPException(status_code=e.http_status if e.http_status != 200 else 400,
                            detail={"error_code": e.error_code, "message": e.message})
