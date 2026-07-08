"""Thin wrapper around ansible-runner: launches playbooks against the fleet
inventory and gives the rest of the app a way to read back events/results.

Event buffers live in-process, keyed by deployment id. That's fine for a
single uvicorn worker; a multi-worker deployment would need Mongo/Redis
instead since each worker has its own memory.
"""
import asyncio
import functools
import os
import threading
from typing import Optional

import ansible_runner

from app.config import settings

_deployment_events: dict[str, list[dict]] = {}
_lock = threading.Lock()


def _event_handler(deployment_id: str):
    def handler(event: dict) -> bool:
        with _lock:
            _deployment_events.setdefault(deployment_id, []).append(event)
        return True

    return handler


def get_events(deployment_id: str) -> list[dict]:
    with _lock:
        return list(_deployment_events.get(deployment_id, []))


def clear_events(deployment_id: str) -> None:
    with _lock:
        _deployment_events.pop(deployment_id, None)


def _run_sync(deployment_id: str, playbook: str, limit: Optional[str], extravars: dict):
    # ansible-runner does not create private_data_dir itself; it must exist first.
    private_data_dir = f"{settings.ansible_private_data_dir}/{deployment_id}"
    os.makedirs(private_data_dir, exist_ok=True)
    return ansible_runner.run(
        private_data_dir=private_data_dir,
        project_dir=settings.ansible_project_dir,
        playbook=playbook,
        inventory=settings.ansible_inventory,
        limit=limit,
        extravars=extravars,
        event_handler=_event_handler(deployment_id),
        quiet=True,
    )


async def run_playbook(
    deployment_id: str,
    playbook: str,
    limit: Optional[str] = None,
    extravars: Optional[dict] = None,
):
    """Runs ansible-runner (blocking) on a worker thread and returns the Runner."""
    loop = asyncio.get_running_loop()
    fn = functools.partial(_run_sync, deployment_id, playbook, limit, extravars or {})
    return await loop.run_in_executor(None, fn)


def summarize_stats(runner) -> dict:
    stats = runner.stats or {}

    def total(key: str) -> int:
        return sum((stats.get(key) or {}).values())

    return {
        "ok": total("ok"),
        "changed": total("changed"),
        "failures": total("failures"),
        "unreachable": total("dark"),
        "skipped": total("skipped"),
    }


def extract_device_metrics(events: list[dict]) -> dict[str, dict]:
    """host -> device_metrics dict, pulled from the 'Report device metrics' task."""
    metrics_by_host: dict[str, dict] = {}
    for event in events:
        data = event.get("event_data", {})
        if event.get("event") == "runner_on_ok" and data.get("task") == "Report device metrics":
            host = data.get("host")
            metrics = (data.get("res") or {}).get("device_metrics")
            if host and metrics:
                metrics_by_host[host] = metrics
    return metrics_by_host


def extract_unreachable_hosts(events: list[dict]) -> set[str]:
    unreachable = set()
    for event in events:
        if event.get("event") == "runner_on_unreachable":
            host = event.get("event_data", {}).get("host")
            if host:
                unreachable.add(host)
    return unreachable


def extract_stdout_lines(events: list[dict]) -> list[str]:
    return [event["stdout"] for event in events if event.get("stdout")]
