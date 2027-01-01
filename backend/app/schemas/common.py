"""Shared Pydantic schemas for API responses."""

from __future__ import annotations

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    error: str
    detail: str


class Vector3Schema(BaseModel):
    x: float
    y: float
    z: float
