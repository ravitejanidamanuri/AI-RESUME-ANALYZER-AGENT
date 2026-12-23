"""Pydantic request and response schemas."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class JobMatchRequest(BaseModel):
    job_title: str = Field(default="", max_length=160)
    company: str = Field(default="", max_length=160)
    job_description: str = Field(..., min_length=30, max_length=25000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    job_description: Optional[str] = Field(default=None, max_length=25000)


class ApiKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=10, max_length=256)
    model: Optional[str] = Field(default=None, max_length=100)


class ResumeSummaryResponse(BaseModel):
    id: int
    filename: str
    file_type: str
    file_size: int
    word_count: int
    page_count: int
    metadata: Dict[str, Any]
    created_at: str
    latest_ats_score: Optional[int] = None


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    gemini_configured: bool
    gemini_model: str
