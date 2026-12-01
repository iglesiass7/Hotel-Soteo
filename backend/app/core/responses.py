"""Formato único de respuesta para las tools de ElevenLabs.

Los errores de negocio se devuelven con HTTP 200 y status="error": así ElevenLabs le pasa
el cuerpo al LLM y el agente puede explicar el problema. Auth inválida → HTTP 401.
"""
from typing import Any


class ServiceError(Exception):
    def __init__(self, error_code: str, message: str, data: dict | None = None, http_status: int = 200):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.data = data or {}
        self.http_status = http_status


def ok(data: Any = None, message: str = "") -> dict:
    return {"status": "ok", "data": data or {}, "message_for_agent": message, "error_code": None}


def fail(error_code: str, message: str, data: dict | None = None) -> dict:
    return {"status": "error", "data": data or {}, "message_for_agent": message, "error_code": error_code}
