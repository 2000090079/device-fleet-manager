from fastapi import APIRouter, HTTPException

from app.db import devices_collection

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("")
async def list_devices():
    return await devices_collection.find({}, {"_id": 0}).to_list(length=None)


@router.get("/{device_id}")
async def get_device(device_id: str):
    device = await devices_collection.find_one({"device_id": device_id}, {"_id": 0})
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device
