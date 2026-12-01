"""Verificación de webhooks de Resend (firmados con Svix).

Contenido firmado: "{svix-id}.{svix-timestamp}.{cuerpo crudo}", HMAC-SHA256 con la clave
(sin el prefijo whsec_, decodificada de base64). El header svix-signature trae una o más
firmas "v1,<base64>" separadas por espacios. Doc: docs.svix.com/receiving/verifying-payloads/how-manual
"""
import base64
import hashlib
import hmac
import time

TOLERANCE_SECONDS = 5 * 60


class InvalidSignature(Exception):
    pass


def sign(secret: str, msg_id: str, timestamp: str, body: bytes) -> str:
    key = base64.b64decode(secret.removeprefix("whsec_"))
    content = f"{msg_id}.{timestamp}.".encode() + body
    return base64.b64encode(hmac.new(key, content, hashlib.sha256).digest()).decode()


def verify(secret: str, headers: dict[str, str], body: bytes, now: float | None = None) -> None:
    msg_id = headers.get("svix-id", "")
    timestamp = headers.get("svix-timestamp", "")
    signatures = headers.get("svix-signature", "")
    if not (msg_id and timestamp and signatures):
        raise InvalidSignature("faltan headers svix-*")
    try:
        ts = int(timestamp)
    except ValueError as e:
        raise InvalidSignature("timestamp inválido") from e
    if abs((now or time.time()) - ts) > TOLERANCE_SECONDS:
        raise InvalidSignature("timestamp fuera de tolerancia")
    try:
        expected = sign(secret, msg_id, timestamp, body)
    except (ValueError, TypeError) as e:
        raise InvalidSignature("clave de firma mal formada") from e
    for entry in signatures.split():
        _, _, sig = entry.partition(",")
        if sig and hmac.compare_digest(sig, expected):
            return
    raise InvalidSignature("firma no coincide")
