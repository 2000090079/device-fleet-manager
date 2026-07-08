import { useState } from "react";
import { triggerDeployment } from "../api.js";

export default function DeploymentPanel({ onTriggered }) {
  const [version, setVersion] = useState("1.0.0");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function run(playbookKey, extravars) {
    setBusy(true);
    setError(null);
    try {
      const result = await triggerDeployment({ playbookKey, extravars });
      onTriggered(result.deployment_id, playbookKey);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="deployment-panel">
      <h2>Deploy</h2>
      <div className="deployment-actions">
        <button disabled={busy} onClick={() => run("ping-metrics", {})}>
          Run health check
        </button>
        <button disabled={busy} onClick={() => run("deploy-webservice", { app_version: version })}>
          Install web service ({version})
        </button>
        <button disabled={busy} onClick={() => run("rolling-update", { app_version: version })}>
          Rolling update ({version})
        </button>
        <input
          value={version}
          onChange={(e) => setVersion(e.target.value)}
          placeholder="app version, e.g. 1.1.0"
        />
      </div>
      {error && <div className="error">{error}</div>}
    </div>
  );
}
