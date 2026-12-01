"""Hashes, HMAC, códigos y contextos firmados."""
import hashlib
import hmac
import secrets
import string
import unicodedata

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .config import settings

_serializer = URLSafeTimedSerializer(settings.signing_secret)


def normalize_document(doc: str) -> str:
    return "".join(ch for ch in doc.upper() if ch.isalnum())


def normalize_name(name: str) -> str:
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return " ".join(n.lower().split())


def document_lookup_hash(doc: str) -> str:
    """HMAC del documento normalizado: permite búsqueda exacta sin guardarlo en claro."""
    return hmac.new(settings.document_hmac_secret.encode(), normalize_document(doc).encode(), hashlib.sha256).hexdigest()


def hash_secret(value: str) -> str:
    """Hash de códigos, PIN y tokens (HMAC con secreto del servidor)."""
    return hmac.new(settings.signing_secret.encode(), value.strip().upper().encode(), hashlib.sha256).hexdigest()


def verify_secret(value: str, hashed: str | None) -> bool:
    return bool(hashed) and hmac.compare_digest(hash_secret(value), hashed)


def random_token(nbytes: int = 24) -> str:
    return secrets.token_urlsafe(nbytes)


def numeric_code(length: int = 6) -> str:
    return "".join(secrets.choice(string.digits) for _ in range(length))


def pickup_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O/1/I para dictar por voz
    return "".join(secrets.choice(alphabet) for _ in range(6))


def public_reference(prefix: str) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return f"{prefix}-" + "".join(secrets.choice(alphabet) for _ in range(6))


def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
    return hmac.compare_digest(dk.hex(), digest)


def sign_context(kind: str, payload: dict) -> str:
    return _serializer.dumps({"k": kind, **payload}, salt=kind)


def read_context(kind: str, token: str, max_age_seconds: int) -> dict | None:
    try:
        data = _serializer.loads(token, salt=kind, max_age=max_age_seconds)
    except (BadSignature, SignatureExpired):
        return None
    return data if data.get("k") == kind else None
