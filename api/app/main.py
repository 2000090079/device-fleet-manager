from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import devices_collection
from app.routers import deployments, devices
from app.models.device import DeviceStatus

# Mirrors ansible/inventory/hosts.ini. Seeded on startup so devices show up
# in the fleet list (as "unknown") even before the first successful playbook run.
FLEET_SEED = [
    {"device_id": "dev-001", "hostname": "target1", "site": "warehouse-a"},
    {"device_id": "dev-002", "hostname": "target2", "site": "warehouse-a"},
    {"device_id": "dev-003", "hostname": "target3", "site": "substation-7"},
]


async def _seed_fleet_inventory():
    for entry in FLEET_SEED:
        await devices_collection.update_one(
            {"device_id": entry["device_id"]},
            {
                "$setOnInsert": {
                    **entry,
                    "status": DeviceStatus.UNKNOWN,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
            upsert=True,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _seed_fleet_inventory()
    yield


app = FastAPI(title="Device Fleet Configuration Manager", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(devices.router)
app.include_router(deployments.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
