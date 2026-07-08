from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DeviceStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    UPDATING = "updating"
    UNKNOWN = "unknown"


class CpuMetrics(BaseModel):
    vcpus: Optional[int] = None
    load_1m: Optional[float] = None
    load_5m: Optional[float] = None
    load_15m: Optional[float] = None


class MemoryMetrics(BaseModel):
    total_mb: Optional[float] = None
    free_mb: Optional[float] = None
    used_percent: Optional[float] = None


class DiskMetrics(BaseModel):
    mount: Optional[str] = None
    size_total_gb: Optional[float] = None
    size_available_gb: Optional[float] = None
    used_percent: Optional[float] = None


class Device(BaseModel):
    device_id: str
    hostname: str
    site: Optional[str] = None
    status: DeviceStatus = DeviceStatus.UNKNOWN
    os: Optional[str] = None
    kernel: Optional[str] = None
    uptime_seconds: Optional[int] = None
    cpu: Optional[CpuMetrics] = None
    memory: Optional[MemoryMetrics] = None
    disk: Optional[DiskMetrics] = None
    last_seen: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)
