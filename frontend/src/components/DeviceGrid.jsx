import DeviceCard from "./DeviceCard.jsx";

export default function DeviceGrid({ devices }) {
  if (devices.length === 0) {
    return <div className="empty">No devices in inventory yet.</div>;
  }

  return (
    <div className="device-grid">
      {devices.map((device) => (
        <DeviceCard key={device.device_id} device={device} />
      ))}
    </div>
  );
}
