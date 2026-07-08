import { useCallback, useEffect, useState } from "react";
import DeviceGrid from "./components/DeviceGrid.jsx";
import DeploymentPanel from "./components/DeploymentPanel.jsx";
import LogViewer from "./components/LogViewer.jsx";
import { listDevices } from "./api.js";

export default function App() {
  const [devices, setDevices] = useState([]);
  const [deployment, setDeployment] = useState(null); // { id, playbookKey }
  const [error, setError] = useState(null);

  const refreshDevices = useCallback(async () => {
    try {
      const data = await listDevices();
      setDevices(data);
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    refreshDevices();
    const interval = setInterval(refreshDevices, 3000);
    return () => clearInterval(interval);
  }, [refreshDevices]);

  return (
    <div className="app">
      <header>
        <h1>Device Fleet Configuration Manager</h1>
        <p className="muted">{devices.length} devices tracked</p>
      </header>

      {error && <div className="error">Failed to reach API: {error}</div>}

      <DeviceGrid devices={devices} />

      <DeploymentPanel onTriggered={(id, playbookKey) => setDeployment({ id, playbookKey })} />

      <LogViewer
        deploymentId={deployment?.id}
        playbookKey={deployment?.playbookKey}
        onFinished={refreshDevices}
      />
    </div>
  );
}
