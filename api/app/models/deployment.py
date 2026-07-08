from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DeploymentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class TriggerDeploymentRequest(BaseModel):
    playbook_key: str
    limit: Optional[str] = None
    extravars: dict = Field(default_factory=dict)


class DeploymentStats(BaseModel):
    ok: int = 0
    changed: int = 0
    failures: int = 0
    unreachable: int = 0
    skipped: int = 0


class Deployment(BaseModel):
    id: str
    playbook: str
    limit: Optional[str] = None
    status: DeploymentStatus = DeploymentStatus.PENDING
    stats: DeploymentStats = Field(default_factory=DeploymentStats)
    rc: Optional[int] = None
    error: Optional[str] = None
    started_at: datetime = Field(default_factory=datetime.utcnow)
    finished_at: Optional[datetime] = None
