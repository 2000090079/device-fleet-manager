import { useEffect, useRef, useState } from "react";
import { getDeployment, getDeploymentLogs } from "../api.js";

// Near-real-time via polling, not a websocket — simple, and good enough for
// a handful of hosts and human-scale playbook runs. A real fleet manager at
// higher host counts/run frequency would want SSE or a websocket instead.
export default function LogViewer({ deploymentId, playbookKey, onFinished }) {
  const [status, setStatus] = useState("running");
  const [stats, setStats] = useState(null);
  const [lines, setLines] = useState([]);
  const logEndRef = useRef(null);

  useEffect(() => {
    if (!deploymentId) return undefined;

    let cancelled = false;
    let timer;

    async function poll() {
      try {
        const [dep, logs] = await Promise.all([
          getDeployment(deploymentId),
          getDeploymentLogs(deploymentId),
        ]);
        if (cancelled) return;
        setStatus(dep.status);
        setStats(dep.stats);
        setLines(logs.lines);
        if (dep.status === "running") {
          timer = setTimeout(poll, 1500);
        } else {
          onFinished?.();
        }
      } catch (err) {
        if (!cancelled) {
          setLines((prev) => [...prev, `[dashboard] failed to fetch status: ${err.message}`]);
          timer = setTimeout(poll, 3000);
        }
      }
    }

    setStatus("running");
    poll();

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [deploymentId]);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [lines]);

  if (!deploymentId) {
    return <div className="log-viewer empty">No deployment running. Trigger one above.</div>;
  }

  return (
    <div className="log-viewer">
      <div className="log-viewer-header">
        <strong>{playbookKey}</strong>
        <span className={`badge badge-${status}`}>{status}</span>
        {stats && (
          <span className="muted">
            ok={stats.ok} changed={stats.changed} failures={stats.failures} unreachable=
            {stats.unreachable}
          </span>
        )}
      </div>
      <pre className="log-lines">
        {lines.join("\n")}
        <div ref={logEndRef} />
      </pre>
    </div>
  );
}
