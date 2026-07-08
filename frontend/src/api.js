const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json();
}

export function listDevices() {
  return request("/devices");
}

export function triggerDeployment({ playbookKey, limit, extravars }) {
  return request("/deployments", {
    method: "POST",
    body: JSON.stringify({
      playbook_key: playbookKey,
      limit: limit || null,
      extravars: extravars || {},
    }),
  });
}

export function getDeployment(id) {
  return request(`/deployments/${id}`);
}

export function getDeploymentLogs(id) {
  return request(`/deployments/${id}/logs`);
}
