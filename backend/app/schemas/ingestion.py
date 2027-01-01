"""Ingestion endpoint schemas — matches frontend ingestion contract."""

from __future__ import annotations

from pydantic import BaseModel


class IngestionRecordSchema(BaseModel):
    id: str
    timestamp: str
    level: str
    message: str
    status: str


class IngestionSummary(BaseModel):
    latencyMs: float | None = None
    status: str


class IngestionResponse(BaseModel):
    summary: IngestionSummary
    records: list[IngestionRecordSchema]
