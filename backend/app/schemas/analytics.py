"""
Analytics Schemas with Pydantic V2 ConfigDict.
"""

from typing import Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class AnalyticsEventCreate(BaseModel):
    event_name: str = Field(..., max_length=100)
    properties: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None


class AnalyticsEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: Optional[str] = None
    event_name: str
    properties: Dict[str, Any]
    session_id: Optional[str] = None
    created_at: datetime
