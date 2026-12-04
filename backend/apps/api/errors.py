"""Consistent error envelope: {"error": {"code", "message", "details"}}."""
from rest_framework.response import Response


class ServiceError(Exception):
    """Raised by services/views for expected business-rule failures."""

    def __init__(self, code, message, status=400, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


def _envelope(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details or {}}}


def exception_handler(exc, context):
    # imported lazily: rest_framework.views reads DEFAULT_PERMISSION_CLASSES, which imports modules using ServiceError
    from rest_framework.views import exception_handler as drf_exception_handler

    if isinstance(exc, ServiceError):
        return Response(_envelope(exc.code, exc.message, exc.details), status=exc.status)

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # real 500s are left to Django
    code = getattr(getattr(exc, "detail", None), "code", None) or getattr(exc, "default_code", "error")
    if response.status_code == 400 and isinstance(response.data, (dict, list)):
        response.data = _envelope("validation_error", "Invalid input.", response.data)
    else:
        message = response.data.get("detail") if isinstance(response.data, dict) else str(response.data)
        response.data = _envelope(str(code), str(message))
    return response
