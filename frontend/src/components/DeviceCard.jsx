const STATUS_COLORS = {
  online: "#22c55e",
  offline: "#ef4444",
  updating: "#f59e0b",
  unknown: "#9ca3af",
};

export default function DeviceCard({ device }) {
  const color = STATUS_COLORS[device.status] || STATUS_COLORS.unknown;

  return (
    <div className="device-card">
      <div className="device-card-header">
        <span className="status-dot" style={{ backgroundColor: color }} />
        <strong>{device.device_id}</strong>
        <span className={`status-label status-${device.status}`}>{device.status}</span>
      </div>
      <div className="device-card-body">
        <div>
          {device.hostname}
          {device.site ? ` · ${device.site}` : ""}
        </div>
        {device.os && <div>{device.os}</div>}
        {device.cpu && (
          <div>
            CPU load: {device.cpu.load_1m ?? "—"} ({device.cpu.vcpus ?? "?"} vcpus)
          </div>
        )}
        {device.memory && <div>Mem: {device.memory.used_percent ?? "—"}% used</div>}
        {device.disk && <div>Disk: {device.disk.used_percent ?? "—"}% used</div>}
        {device.last_seen && (
          <div className="muted">last seen {new Date(device.last_seen).toLocaleTimeString()}</div>
        )}
      </div>
    </div>
  );
}
