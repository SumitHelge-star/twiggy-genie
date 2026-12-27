"""Structured domain exceptions shared by REST API and MCP Server."""
from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base error with machine-readable error code, HTTP status, and optional alternatives."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
        alternatives: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        self.alternatives = alternatives or []

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": True,
            "code": self.code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        if self.alternatives:
            payload["alternatives"] = self.alternatives
        return payload


class AuthError(AppError):
    def __init__(self, message: str = "Authentication required", code: str = "UNAUTHORIZED") -> None:
        super().__init__(code, message, status_code=401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Access denied", code: str = "FORBIDDEN") -> None:
        super().__init__(code, message, status_code=403)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", code: str = "NOT_FOUND") -> None:
        super().__init__(code, message, status_code=404)


class ConflictError(AppError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        alternatives: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=409, details=details, alternatives=alternatives)


class GuardrailViolationError(AppError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        alternatives: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=422, details=details, alternatives=alternatives)
