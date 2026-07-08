import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.db import deployments_collection, devices_collection
from app.models.deployment import Deployment, DeploymentStatus, TriggerDeploymentRequest
from app.models.device import Device, DeviceStatus
from app.services import ansible_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/deployments", tags=["deployments"])

# playbook key (used in the API) -> path relative to ansible/ (ansible-runner's project_dir)
ALLOWED_PLAYBOOKS = {
    "ping-metrics": "playbooks/fleet_ping_metrics.yml",
    "deploy-webservice": "playbooks/deploy_webservice.yml",
    "rolling-update": "playbooks/rolling_update.yml",
}

# Playbooks that actually change what's running on a device (as opposed to
# just reading it), so the fleet's status flips to "updating" while they run.
MUTATING_PLAYBOOKS = {"deploy-webservice", "rolling-update"}


@router.post("", status_code=202)
async def trigger_deployment(request: TriggerDeploymentRequest):
    if request.playbook_key not in ALLOWED_PLAYBOOKS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown playbook '{request.playbook_key}'. Choose from {list(ALLOWED_PLAYBOOKS)}",
        )

    deployment_id = str(uuid.uuid4())
    deployment = Deployment(
        id=deployment_id,
        playbook=request.playbook_key,
        limit=request.limit,
        status=DeploymentStatus.RUNNING,
    )
    await deployments_collection.insert_one(deployment.model_dump())

    asyncio.create_task(
        _execute(deployment_id, request.playbook_key, ALLOWED_PLAYBOOKS[request.playbook_key], request.limit, request.extravars)
    )

    return {"deployment_id": deployment_id, "status": DeploymentStatus.RUNNING}


@router.get("/{deployment_id}")
async def get_deployment(deployment_id: str):
    doc = await deployments_collection.find_one({"id": deployment_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return doc


@router.get("/{deployment_id}/logs")
async def get_deployment_logs(deployment_id: str):
    events = ansible_service.get_events(deployment_id)
    return {"deployment_id": deployment_id, "lines": ansible_service.extract_stdout_lines(events)}


async def _execute(deployment_id: str, playbook_key: str, playbook_file: str, limit: Optional[str], extravars: dict):
    if playbook_key in MUTATING_PLAYBOOKS:
        await _mark_hosts_updating(limit)

    try:
        runner = await ansible_service.run_playbook(deployment_id, playbook_file, limit=limit, extravars=extravars)
    except Exception as exc:
        logger.exception("deployment %s (%s) crashed before ansible-runner produced a result", deployment_id, playbook_key)
        await deployments_collection.update_one(
            {"id": deployment_id},
            {
                "$set": {
                    "status": DeploymentStatus.FAILED,
                    "error": str(exc),
                    "finished_at": datetime.now(timezone.utc),
                }
            },
        )
        return

    events = ansible_service.get_events(deployment_id)
    stats = ansible_service.summarize_stats(runner)
    status = DeploymentStatus.SUCCEEDED if runner.status == "successful" else DeploymentStatus.FAILED

    await deployments_collection.update_one(
        {"id": deployment_id},
        {
            "$set": {
                "status": status,
                "stats": stats,
                "rc": runner.rc,
                "finished_at": datetime.now(timezone.utc),
            }
        },
    )

    await _sync_basic_device_status(runner)

    if playbook_key == "ping-metrics":
        await _sync_devices_from_events(events)


async def _mark_hosts_updating(limit: Optional[str]):
    if limit:
        hosts = [h.strip() for h in limit.split(",") if h.strip()]
    else:
        hosts = [d["hostname"] async for d in devices_collection.find({}, {"hostname": 1})]

    for hostname in hosts:
        await devices_collection.update_one(
            {"hostname": hostname},
            {"$set": {"status": DeviceStatus.UPDATING, "updated_at": datetime.now(timezone.utc)}},
        )


async def _sync_basic_device_status(runner):
    """Flips status to online/offline for every host the run actually touched,
    based on ansible-runner's aggregate stats (dark == unreachable)."""
    stats = runner.stats or {}
    touched_hosts: set[str] = set()
    for bucket in stats.values():
        touched_hosts.update(bucket.keys())
    unreachable_hosts = set(stats.get("dark", {}).keys())

    for hostname in touched_hosts:
        new_status = DeviceStatus.OFFLINE if hostname in unreachable_hosts else DeviceStatus.ONLINE
        await devices_collection.update_one(
            {"hostname": hostname},
            {"$set": {"status": new_status, "updated_at": datetime.now(timezone.utc)}},
        )


async def _sync_devices_from_events(events: list[dict]):
    """ping-metrics specific: enrich devices with the full telemetry payload."""
    metrics_by_host = ansible_service.extract_device_metrics(events)

    for host, metrics in metrics_by_host.items():
        device = Device(
            device_id=metrics.get("device_id", host),
            hostname=metrics.get("hostname", host),
            status=DeviceStatus.ONLINE,
            os=metrics.get("os"),
            kernel=metrics.get("kernel"),
            uptime_seconds=metrics.get("uptime_seconds"),
            cpu=metrics.get("cpu"),
            memory=metrics.get("memory"),
            disk=metrics.get("disk"),
            last_seen=datetime.now(timezone.utc),
        )
        await devices_collection.update_one(
            {"device_id": device.device_id},
            # exclude_none: `site` isn't part of the metrics payload, and a
            # bare model_dump() would null it out, clobbering the value from
            # the initial inventory seed.
            {"$set": device.model_dump(exclude_none=True)},
            upsert=True,
        )
